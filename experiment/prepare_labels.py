"""
Build (or refresh) the labelling sheet: one row per (JD requirement, resume).

    python -m experiment.prepare_labels [--data data] [--drop-headings]

--drop-headings removes JD sub-headings ("AI Frameworks & Tools") from the rows.
Use it for every v2 dataset. Never use it on the v1 data in data/: that would
change the frozen v1 rows and their indices.

If <data>/pairs.csv exists (columns jd_id,resume_id), only the pairs it lists are
written; otherwise every JD is paired with every resume (the v1 design). v2 uses
pairs.csv so each resume is only matched with postings chosen for it.

Re-running is safe: labels you've already filled in are kept, matched on
(jd_id, resume_id, requirement text). No model scores are written anywhere in
the sheet, so labelling stays blind.
"""
import argparse
import csv
from pathlib import Path

from .data import (ENCODING, LABEL_COLUMNS, jd_requirements, load_jds, load_resumes,
                   resume_lines, write_csv)


def read_pairs(data_dir: Path, jds: dict, resumes: dict):
    """The (jd_id, resume_id) pairs to label, or None if there is no pairs.csv."""
    path = Path(data_dir) / "pairs.csv"
    if not path.exists():
        return None
    with open(path, newline="", encoding=ENCODING) as f:
        pairs = [(r["jd_id"].strip(), r["resume_id"].strip()) for r in csv.DictReader(f)]
    if not pairs:
        raise ValueError(f"{path} lists no pairs")
    for jid, rid in pairs:
        if jid not in jds:
            raise ValueError(f"pairs.csv: unknown jd_id '{jid}'")
        if rid not in resumes:
            raise ValueError(f"pairs.csv: unknown resume_id '{rid}'")
    if len(set(pairs)) != len(pairs):
        raise ValueError("pairs.csv: duplicate pair")
    return set(pairs)


def prepare(data_dir: Path, drop_headings: bool = False) -> dict:
    data_dir = Path(data_dir)
    jds, resumes = load_jds(data_dir), load_resumes(data_dir)
    pairs = read_pairs(data_dir, jds, resumes)

    line_rows = []
    for rid, text in resumes.items():
        lines = resume_lines(text)
        if not lines:
            raise ValueError(f"Resume '{rid}' produced no usable lines")
        line_rows += [{"resume_id": rid, "line_idx": i, "line": line} for i, line in enumerate(lines)]
    write_csv(data_dir / "resume_lines.csv", ["resume_id", "line_idx", "line"], line_rows)

    existing = {}
    labels_path = data_dir / "labels.csv"
    if labels_path.exists():
        with open(labels_path, newline="", encoding=ENCODING) as f:
            for r in csv.DictReader(f):
                existing[(r["jd_id"], r["resume_id"], r["requirement"])] = r

    rows, kept = [], 0
    for jid, jd_text in jds.items():
        reqs = jd_requirements(jd_text, drop_headings=drop_headings)
        if not reqs:
            raise ValueError(f"JD '{jid}' produced no requirements")
        for rid in resumes:
            if pairs is not None and (jid, rid) not in pairs:
                continue
            for i, req in enumerate(reqs):
                old = existing.pop((jid, rid, req), None)
                kept += bool(old and old.get("label"))
                rows.append({
                    "pair_id": f"{jid}|{rid}|{i}", "jd_id": jid, "resume_id": rid,
                    "req_idx": i, "requirement": req,
                    "label": old["label"] if old else "",
                    "evidence_lines": old["evidence_lines"] if old else "",
                    "notes": old["notes"] if old else "",
                })
    write_csv(labels_path, LABEL_COLUMNS, rows)
    dropped = sum(1 for r in existing.values() if r.get("label"))
    return {"rows": len(rows), "kept_labels": kept, "dropped_labels": dropped,
            "jds": len(jds), "resumes": len(resumes), "resume_lines": len(line_rows),
            "pairs": len(pairs) if pairs is not None else len(jds) * len(resumes)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--drop-headings", action="store_true",
                    help="remove JD sub-headings (v2 data only, never the v1 data)")
    args = ap.parse_args(argv)
    s = prepare(Path(args.data), drop_headings=args.drop_headings)
    print(f"{s['jds']} JDs, {s['resumes']} resumes, {s['pairs']} pairs -> "
          f"{s['rows']} rows in {args.data}/labels.csv")
    print(f"Kept {s['kept_labels']} existing labels.")
    if s["dropped_labels"]:
        print(f"WARNING: {s['dropped_labels']} labelled rows no longer match any requirement "
              f"(a JD or the parser changed) and were dropped.")
    print(f"Resume lines with their numbers: {args.data}/resume_lines.csv")


if __name__ == "__main__":
    main()
