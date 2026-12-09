"""
Hand error analysis of the pre-registered test run (baseline vs primary embedding model).

    python -m experiment.error_analysis export    # errors_test.csv -> results/private/errors_test.xlsx
    python -m experiment.error_analysis import    # xlsx -> errors_test.csv + results/error_analysis.md

The workbook and the CSV contain resume text and stay git-ignored. The summary
(results/error_analysis.md) holds only counts and requirement IDs, so it can be committed.
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from experiment.data import ENCODING, parse_evidence, read_labels, write_csv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

# Pre-registered categories (EXPERIMENT.md, "Error analysis"), with the definitions used.
CATEGORIES = {
    "synonym": "Same thing under a different name or abbreviation (LLM / large language model, JS / JavaScript).",
    "paraphrase": "Same meaning, said in different words or sentence structure, not a single-term swap.",
    "generic word": "The method matched on low-value general words (experience, data, build, team, systems) instead of "
                    "what the requirement is really about. Missed gap: those words made an unrelated line look like proof. "
                    "False gap: they decided which line was picked or scored, so the real proof was overlooked.",
    "soft skill": "Requirement is a trait or soft skill (communication, ownership, curiosity) that the resume shows only indirectly, if at all.",
    "exact-term needed": "Requirement hinges on one specific term or fact (SQL, CUDA, Agile, 2:1 grade) and the method did not "
                         "handle that key term. Missed gap: a merely related line was accepted (Docker for Kubernetes). "
                         "False gap: the resume does contain the key term, but the method did not pick up on it.",
    "label ambiguity": "Looking again, my own label is debatable (e.g. partial vs missing). The test label is NOT changed; this is only recorded.",
    "parser problem": "The requirement or resume line was split or extracted badly, so no method could match it properly.",
    "other": "None of the above. Explain in notes.",
}
SHEET = [("method", 13), ("pair_id", 4), ("jd", 12), ("error", 11), ("your_label", 10),
         ("requirement", 55), ("line_the_method_picked", 50), ("your_evidence_lines", 50),
         ("error_category", 17), ("notes", 35)]
WRAP = Alignment(wrap_text=True, vertical="top")
BOLD = Font(bold=True)
SHADE = PatternFill("solid", fgColor="EEF4F3")


def _paths(split: str):
    priv = RESULTS / "private"
    return priv / f"errors_{split}.csv", priv / f"errors_{split}.xlsx", RESULTS / f"error_analysis_{split}.md"


def _read_errors(path: Path):
    with open(path, newline="", encoding=ENCODING) as f:
        return list(csv.DictReader(f))


def _resume_text(data_dir: Path):
    with open(data_dir / "resume_lines.csv", newline="", encoding=ENCODING) as f:
        return {(r["resume_id"], int(r["line_idx"])): r["line"] for r in csv.DictReader(f)}


def export(split: str = "test", data_dir: Path = DATA, force: bool = False) -> Path:
    csv_path, xlsx, _ = _paths(split)
    if xlsx.exists() and not force:
        raise FileExistsError(f"{xlsx} exists and may hold your categories. Use --force to overwrite.")
    errors = _read_errors(csv_path)
    labels = {r["pair_id"]: r for r in read_labels(data_dir)}
    lines = _resume_text(data_dir)
    # Group both methods' errors on the same requirement next to each other.
    errors.sort(key=lambda r: (r["pair_id"].split("|")[0], int(r["pair_id"].split("|")[-1]), r["method"]))

    wb = Workbook()
    ws = wb.active
    ws.title = "errors"
    ws.append([c for c, _ in SHEET])
    for i, (_, w) in enumerate(SHEET):
        letter = chr(ord("A") + i)
        ws.column_dimensions[letter].width = w
        ws[f"{letter}1"].font = BOLD
    ws.column_dimensions["B"].hidden = True
    pairs = list(dict.fromkeys(r["pair_id"] for r in errors))
    for r in errors:
        lab = labels[r["pair_id"]]
        ev = "\n".join(f"[{i}] {lines[(lab['resume_id'], i)]}" for i in parse_evidence(lab["evidence_lines"]))
        ws.append([r["method"], r["pair_id"], lab["jd_id"], r["error"], r["label"], r["requirement"],
                   r["best_line"], ev or "(none: you labelled it missing)",
                   r.get("error_category", ""), r.get("notes", "")])
        shaded = pairs.index(r["pair_id"]) % 2 == 1
        for c in range(1, len(SHEET) + 1):
            cell = ws.cell(ws.max_row, c)
            cell.alignment = WRAP
            if shaded:
                cell.fill = SHADE
    last = ws.max_row
    dv = DataValidation(type="list", formula1='"' + ",".join(CATEGORIES) + '"', allow_blank=True,
                        showErrorMessage=True, errorTitle="Category", error="Pick a category from the list.")
    ws.add_data_validation(dv)
    dv.add(f"I2:I{last}")
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = f"A1:J{last}"

    guide = wb.create_sheet("categories")
    guide.append(["category", "use it when"])
    guide["A1"].font = guide["B1"].font = BOLD
    guide.column_dimensions["A"].width = 18
    guide.column_dimensions["B"].width = 110
    for k, v in CATEGORIES.items():
        guide.append([k, v])
        guide.cell(guide.max_row, 2).alignment = WRAP
    guide.append([])
    guide.append(["error", "false gap = the method said MISSING, but you labelled it covered/partial"])
    guide.append(["", "missed gap = the method said COVERED, but you labelled it missing"])
    wb.save(xlsx)
    return xlsx


def import_(split: str = "test") -> Path:
    csv_path, xlsx, summary_path = _paths(split)
    errors = _read_errors(csv_path)
    by_key = {(r["method"], r["pair_id"]): r for r in errors}
    ws = load_workbook(xlsx, read_only=True)["errors"]
    it = ws.iter_rows(values_only=True)
    header = list(next(it))
    col = {name: header.index(name) for name, _ in SHEET}
    for v in it:
        key = (v[col["method"]], v[col["pair_id"]])
        if key[1] is None:
            continue
        if key not in by_key:
            raise ValueError(f"Row {key} is not in {csv_path.name}.")
        cat = (v[col["error_category"]] or "").strip().lower()
        if cat and cat not in CATEGORIES:
            raise ValueError(f"{key}: unknown category '{cat}'.")
        by_key[key]["error_category"] = cat
        by_key[key]["notes"] = (v[col["notes"]] or "").strip()
    write_csv(csv_path, list(errors[0].keys()), errors)
    summary_path.write_text(summarize(errors, split), encoding="utf-8")
    return summary_path


def summarize(errors, split: str) -> str:
    methods = list(dict.fromkeys(r["method"] for r in errors))
    done = sum(bool(r["error_category"]) for r in errors)
    table = defaultdict(Counter)
    for r in errors:
        table[(r["error_category"] or "(not yet categorised)", r["error"])][r["method"]] += 1
    out = [f"# Error analysis: {split.upper()}", "",
           f"Hand-categorised errors of {' and '.join(methods)} at the dev-chosen thresholds "
           f"({done}/{len(errors)} categorised). Generated by `python -m experiment.error_analysis import`; "
           "resume text is kept out of this file.", "",
           "*False gap* = the method said missing, the label is covered/partial. "
           "*Missed gap* = the method said covered, the label is missing.", "",
           "| Category | Error | " + " | ".join(methods) + " |",
           "|---|---|" + "---|" * len(methods)]
    order = list(CATEGORIES) + ["(not yet categorised)"]
    for (cat, err) in sorted(table, key=lambda k: (order.index(k[0]), k[1])):
        out.append(f"| {cat} | {err} | " + " | ".join(str(table[(cat, err)][m]) for m in methods) + " |")
    totals = Counter(r["method"] for r in errors)
    out.append("| **total** | | " + " | ".join(f"**{totals[m]}**" for m in methods) + " |")
    shared = set.intersection(*[{r["pair_id"] for r in errors if r["method"] == m} for m in methods])
    out += ["", f"Requirements where both methods were wrong: {len(shared)}.", ""]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("action", choices=["export", "import"])
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.action == "export":
        print(f"Wrote {export(a.split, force=a.force)}")
    else:
        print(f"Wrote {import_(a.split)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
