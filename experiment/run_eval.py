"""
Run every method and write the results report.

    python -m experiment.run_eval --eval dev     # explore as much as you like
    python -m experiment.run_eval --eval test    # the one-shot, pre-registered run

Everything that is CHOSEN (thresholds, hybrid weight, which embedding model is
the primary comparison) is chosen on dev, then applied unchanged to whichever
split is being evaluated. Every test run is appended to results/TEST_RUNS.md
with the git commit, so the number of times test was looked at is on record.
"""
import argparse
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .data import NA, load_resumes, parse_evidence, read_labels, resume_lines, write_csv
from .methods import EMBEDDING_MODELS, available_methods, hybrid
from .metrics import (auprc, best_threshold, cluster_bootstrap, evidence_accuracy,
                      gap_labels, paired_delta, prf)
from .split import check_labels_complete, load_split, verify

BASELINE = "tfidf_cosine"
ALPHAS = [round(a, 1) for a in np.linspace(0, 1, 11)]


def _git_state(repo: Path) -> str:
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo,
                                capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=repo,
                               capture_output=True, text=True, check=True).stdout.strip()
        return commit + (" (uncommitted changes)" if dirty else "")
    except Exception:
        return "unknown"


def score_all(rows, resumes, methods):
    """Return {method: {group: matrix}} and the requirement order per group."""
    groups = defaultdict(list)
    for r in rows:
        groups[(r["jd_id"], r["resume_id"])].append(r)
    mats = {m: {} for m in methods}
    order = {}
    for key, grp in groups.items():
        grp.sort(key=lambda r: r["req_idx"])
        order[key] = grp
        reqs = [r["requirement"] for r in grp]
        lines = resume_lines(resumes[key[1]])
        for name, fn in methods.items():
            mats[name][key] = fn(reqs, lines)
    return mats, order


def flatten(mats_for_method, order):
    """Per-row support (best line score) and predicted evidence line, keyed by pair_id."""
    support, best = {}, {}
    for key, mat in mats_for_method.items():
        for i, r in enumerate(order[key]):
            j = int(np.argmax(mat[i]))
            support[r["pair_id"]] = float(mat[i][j])
            best[r["pair_id"]] = j
    return support, best


def run(data_dir: Path, eval_split: str, out_dir: Path, n_boot: int = 2000,
        include_embeddings: bool = True) -> Path:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    problems = check_labels_complete(data_dir) + verify(data_dir)
    if problems:
        raise SystemExit("Cannot evaluate:\n  " + "\n  ".join(problems[:20]))
    split = load_split(data_dir)
    all_rows = read_labels(data_dir)
    # n/a rows (v2) cannot be judged from a resume, so no method is scored on them.
    rows = [r for r in all_rows if r["label"] != NA]
    n_na = len(all_rows) - len(rows)
    resumes = load_resumes(data_dir)
    methods = available_methods(include_embeddings)
    mats, order = score_all(rows, resumes, methods)

    dev_ids, eval_ids = set(split["dev"]), set(split[eval_split])
    in_dev = lambda pid: pid.split("|")[0] in dev_ids  # noqa: E731
    label_of = {r["pair_id"]: r["label"] for r in rows}

    # Hybrids: one per embedding model, alpha chosen on dev AUPRC.
    chosen_alpha = {}
    emb_keys = [k for k in EMBEDDING_MODELS if k in methods]
    for ek in emb_keys:
        best_a, best_v = None, -1.0
        for a in ALPHAS:
            mixed = {g: hybrid(mats[ek][g], mats[BASELINE][g], a) for g in mats[ek]}
            sup, _ = flatten(mixed, order)
            pids = [p for p in sup if in_dev(p)]
            v = auprc(gap_labels([label_of[p] for p in pids]), np.array([sup[p] for p in pids]))
            if v > best_v:
                best_a, best_v = a, v
        if best_a is None:  # dev has no gaps (or only gaps): AUPRC undefined, can't tune
            continue
        chosen_alpha[ek] = best_a
        mats[f"hybrid_{ek}"] = {g: hybrid(mats[ek][g], mats[BASELINE][g], best_a) for g in mats[ek]}

    flat = {m: flatten(mats[m], order) for m in mats}
    dev_p = [r["pair_id"] for r in rows if in_dev(r["pair_id"])]
    eval_rows = [r for r in rows if r["jd_id"] in eval_ids]
    ev_p = [r["pair_id"] for r in eval_rows]
    y_dev = gap_labels([label_of[p] for p in dev_p])
    y = gap_labels([label_of[p] for p in ev_p])
    y_sens = gap_labels([label_of[p] for p in ev_p], partial_is_gap=True)
    groups = [r["jd_id"] for r in eval_rows]
    gold = [parse_evidence(r["evidence_lines"]) for r in eval_rows]
    labels = [r["label"] for r in eval_rows]

    # Primary embedding model = the one with the best DEV AUPRC (chosen before test).
    primary_emb = None
    if emb_keys:
        primary_emb = max(emb_keys, key=lambda k: auprc(
            y_dev, np.array([flat[k][0][p] for p in dev_p])))

    results, thresholds = [], {}
    for m in mats:
        sup = np.array([flat[m][0][p] for p in ev_p])
        thresholds[m] = best_threshold(y_dev, np.array([flat[m][0][p] for p in dev_p]))
        lo, hi = cluster_bootstrap(groups, lambda idx, s=sup: auprc(y[idx], s[idx]), n_boot)
        res = {"method": m, "auprc": auprc(y, sup), "lo": lo, "hi": hi,
               "auprc_partial_gap": auprc(y_sens, sup), "threshold": thresholds[m],
               **prf(y, sup, thresholds[m]),
               "evidence_acc": evidence_accuracy([flat[m][1][p] for p in ev_p], gold, labels)}
        if m != BASELINE:
            res["vs_baseline"] = paired_delta(
                groups, y, np.array([flat[BASELINE][0][p] for p in ev_p]), sup, n_boot)
        results.append(res)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "private").mkdir(exist_ok=True)

    # Per-row predictions (no resume text, safe to commit).
    pred_rows = []
    for r in eval_rows:
        row = {"pair_id": r["pair_id"], "label": r["label"], "evidence_lines": r["evidence_lines"]}
        for m in mats:
            row[f"{m}_support"] = round(flat[m][0][r["pair_id"]], 4)
            row[f"{m}_line"] = flat[m][1][r["pair_id"]]
        pred_rows.append(row)
    write_csv(out_dir / f"predictions_{eval_split}.csv", list(pred_rows[0]), pred_rows)

    # Errors of the primary comparison, WITH resume text: git-ignored, for error analysis.
    lines_of = {rid: resume_lines(t) for rid, t in resumes.items()}
    err_rows = []
    for m in [BASELINE] + ([primary_emb] if primary_emb else []):
        for r in eval_rows:
            p = r["pair_id"]
            pred_gap = flat[m][0][p] < thresholds[m]
            true_gap = r["label"] == "missing"
            if pred_gap != true_gap:
                err_rows.append({
                    "method": m, "pair_id": p, "error": "false gap" if pred_gap else "missed gap",
                    "label": r["label"], "requirement": r["requirement"],
                    "best_line": lines_of[r["resume_id"]][flat[m][1][p]],
                    "support": round(flat[m][0][p], 4), "error_category": "", "notes": ""})
    write_csv(out_dir / "private" / f"errors_{eval_split}.csv",
              ["method", "pair_id", "error", "label", "requirement", "best_line", "support",
               "error_category", "notes"], err_rows)

    report = _report(eval_split, split, rows, eval_rows, results, chosen_alpha, primary_emb,
                     include_embeddings and not emb_keys, n_boot, _git_state(Path.cwd()), n_na)
    path = out_dir / f"results_{eval_split}.md"
    path.write_text(report, encoding="utf-8")

    if eval_split == "test":
        log = out_dir / "TEST_RUNS.md"
        if not log.exists():
            log.write_text("# Test-set runs\n\nEvery evaluation on the test split, appended "
                           "automatically. The pre-registered result is the first one.\n\n",
                           encoding="utf-8")
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"- {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC, commit {_git_state(Path.cwd())}\n")
    return path


def _fmt(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def _report(split_name, split, rows, eval_rows, results, alphas, primary_emb, emb_missing,
            n_boot, git, n_na=0):
    counts = Counter(r["label"] for r in eval_rows)
    title = "TEST (pre-registered)" if split_name == "test" else "DEV (exploration; thresholds in-sample)"
    out = [f"# Results: {title}", "",
           f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC from commit {git}. "
           f"Do not edit by hand; rerun `python -m experiment.run_eval --eval {split_name}`.", "",
           "## Data", "",
           f"- {len({r['jd_id'] for r in eval_rows})} JDs, "
           f"{len({r['resume_id'] for r in eval_rows})} resume(s), {len(eval_rows)} requirement pairs",
           f"- Labels: {counts.get('covered', 0)} covered, {counts.get('partial', 0)} partial, "
           f"{counts.get('missing', 0)} missing (gap rate {counts.get('missing', 0) / max(1, len(eval_rows)):.0%})",
           f"- Split seed {split['seed']}, test hash `{split['test_sha256'][:16]}…`", ""]
    if n_na:  # only v2 data has n/a; keeps v1 reports byte-identical
        out.insert(-2, f"- {n_na} rows labelled n/a (not assessable) were excluded, across both splits")
    if emb_missing:
        out += ["> Embedding models were skipped: `sentence-transformers` is not installed "
                "(`pip install -r requirements-experiment.txt`).", ""]
    out += ["## Gap detection", "",
            f"Primary metric: AUPRC for the gap class, with a 95% cluster-bootstrap interval "
            f"over JDs ({n_boot} resamples). Threshold for P/R/F1 chosen on dev by F1.", "",
            "| Method | AUPRC [95% CI] | AUPRC (partial = gap) | Precision | Recall | F1 | Evidence acc. |",
            "|---|---|---|---|---|---|---|"]
    for r in sorted(results, key=lambda r: -(r["auprc"] if not np.isnan(r["auprc"]) else -1)):
        name = r["method"] + (" **(baseline)**" if r["method"] == BASELINE else "") + \
            (" **(primary)**" if r["method"] == primary_emb else "")
        out.append(f"| {name} | {_fmt(r['auprc'])} [{_fmt(r['lo'])}, {_fmt(r['hi'])}] | "
                   f"{_fmt(r['auprc_partial_gap'])} | {_fmt(r['precision'])} | {_fmt(r['recall'])} | "
                   f"{_fmt(r['f1'])} | {_fmt(r['evidence_acc'])} |")
    out += ["", f"## Difference from the baseline ({BASELINE})", "",
            "Paired cluster bootstrap. `p` = share of resamples where the method does NOT beat the baseline.", "",
            "| Method | Δ AUPRC [95% CI] | p |", "|---|---|---|"]
    for r in results:
        if "vs_baseline" in r:
            d = r["vs_baseline"]
            out.append(f"| {r['method']} | {d['delta']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}] | {_fmt(d['p_not_better'])} |")
    if alphas:
        out += ["", "## Choices made on dev", ""]
        out += [f"- hybrid_{k}: alpha = {a} (weight on embeddings)" for k, a in alphas.items()]
        if primary_emb:
            out.append(f"- Primary embedding model (best dev AUPRC): **{primary_emb}**")
    out += ["", "Errors of the baseline and primary model, with resume text, are in "
            f"`results/private/errors_{split_name}.csv` (git-ignored) for error analysis.", ""]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--eval", choices=["dev", "test"], required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--no-embeddings", action="store_true")
    args = ap.parse_args(argv)
    if args.eval == "test" and (Path(args.out) / "TEST_RUNS.md").exists():
        print("NOTE: test has been evaluated before (see results/TEST_RUNS.md). "
              "This run will be logged too.", file=sys.stderr)
    path = run(Path(args.data), args.eval, Path(args.out), args.bootstrap, not args.no_embeddings)
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
