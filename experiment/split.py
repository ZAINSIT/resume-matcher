"""
Create or verify the dev/test split. Split is by JOB DESCRIPTION, never by row,
so a JD's requirements can't leak between dev and test.

    python -m experiment.split [--data data] [--seed 13] [--dev-frac 0.4]
    python -m experiment.split --verify

The split records a SHA-256 over the test JDs' text AND their labels. Commit
split.json before running any method on test; --verify then proves neither the
test JDs nor the test labels changed afterwards.
"""
import argparse
import hashlib
import json
import random
import sys
from pathlib import Path
from typing import List

from .data import load_jds, load_resumes, read_labels, resume_lines, validate_labels


def _test_hash(data_dir: Path, test_ids: List[str]) -> str:
    jds = load_jds(data_dir)
    labels = sorted(read_labels(data_dir), key=lambda r: r["pair_id"])
    h = hashlib.sha256()
    for jid in sorted(test_ids):
        h.update(f"JD {jid}\n".encode())
        h.update(jds[jid].replace("\r\n", "\n").encode())
        for r in labels:
            if r["jd_id"] == jid:
                h.update(f"{r['pair_id']}\t{r['label']}\t{r['evidence_lines']}\n".encode())
    return h.hexdigest()


def check_labels_complete(data_dir: Path) -> List[str]:
    counts = {rid: len(resume_lines(t)) for rid, t in load_resumes(data_dir).items()}
    return validate_labels(read_labels(data_dir), counts)


def make_split(data_dir: Path, seed: int = 13, dev_frac: float = 0.4, force: bool = False) -> dict:
    data_dir = Path(data_dir)
    out = data_dir / "split.json"
    if out.exists() and not force:
        raise FileExistsError(f"{out} already exists. The split is meant to be made once; "
                              f"use --force only if you have not run anything on test yet.")
    problems = check_labels_complete(data_dir)
    if problems:
        raise ValueError("Finish labelling before splitting:\n  " + "\n  ".join(problems[:20]))

    jd_ids = sorted({r["jd_id"] for r in read_labels(data_dir)})
    if len(jd_ids) < 4:
        raise ValueError(f"Need at least 4 JDs to split, found {len(jd_ids)}")
    rng = random.Random(seed)
    shuffled = jd_ids[:]
    rng.shuffle(shuffled)
    n_dev = max(1, round(dev_frac * len(jd_ids)))
    split = {
        "seed": seed, "dev_frac": dev_frac,
        "dev": sorted(shuffled[:n_dev]), "test": sorted(shuffled[n_dev:]),
    }
    split["test_sha256"] = _test_hash(data_dir, split["test"])
    out.write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    return split


def load_split(data_dir: Path) -> dict:
    return json.loads((Path(data_dir) / "split.json").read_text(encoding="utf-8"))


def verify(data_dir: Path) -> List[str]:
    """Return problems; empty list means the split and test data are intact."""
    data_dir = Path(data_dir)
    split = load_split(data_dir)
    problems = []
    labelled_ids = {r["jd_id"] for r in read_labels(data_dir)}
    if labelled_ids != set(split["dev"]) | set(split["test"]):
        problems.append("The set of JDs changed since the split was made.")
    if set(split["dev"]) & set(split["test"]):
        problems.append("A JD is in both dev and test.")
    if not problems and _test_hash(data_dir, split["test"]) != split["test_sha256"]:
        problems.append("Test JDs or test labels changed since the split was committed.")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--dev-frac", type=float, default=0.4)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    data = Path(args.data)
    if args.verify:
        problems = verify(data)
        if problems:
            print("SPLIT VERIFICATION FAILED:\n  " + "\n  ".join(problems))
            sys.exit(1)
        print("Split verified: test JDs and labels unchanged.")
        return
    s = make_split(data, args.seed, args.dev_frac, args.force)
    print(f"dev:  {len(s['dev'])} JDs  {s['dev']}")
    print(f"test: {len(s['test'])} JDs  {s['test']}")
    print(f"test_sha256: {s['test_sha256']}")
    print("Now commit data/split.json and EXPERIMENT.md BEFORE running anything on test.")


if __name__ == "__main__":
    main()
