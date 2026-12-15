"""
Label in Excel without Excel ever saving a CSV.

    python -m experiment.workbook export   # labels.csv -> data/labels.xlsx (ready to label)
    python -m experiment.workbook import   # data/labels.xlsx -> labels.csv (+ checks)

    # one workbook per labeller, from the unlabelled labels.csv in another folder:
    python -m experiment.workbook export --data data/calibration --labeller zain
    python -m experiment.workbook import --data data/calibration --labeller zain
    #   -> data/calibration/labels_zain.xlsx -> data/calibration/labels_zain.csv

Excel saves CSVs in whatever format and encoding the machine defaults to, which
silently corrupts them. So the labelling happens in a real .xlsx, and this script
converts it back. The .xlsx holds resume text, so it is git-ignored.
"""
import argparse
import csv
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from experiment.data import (ENCODING, LABEL_COLUMNS, LABELS, read_labels,
                             validate_labels, write_csv)

DATA = Path(__file__).resolve().parent.parent / "data"
XLSX = "labels.xlsx"
# Columns shown in the sheet, with widths. pair_id is kept (hidden) to match rows back.
SHEET_COLUMNS = [("pair_id", 4), ("jd_id", 13), ("req_idx", 5), ("requirement", 70),
                 ("label", 11), ("evidence_lines", 13), ("notes", 40)]
WRAP = Alignment(wrap_text=True, vertical="top")
TOP = Alignment(vertical="top")
BOLD = Font(bold=True)
SHADE = PatternFill("solid", fgColor="EEF4F3")


def _resume_lines(data_dir: Path):
    with open(data_dir / "resume_lines.csv", newline="", encoding=ENCODING) as f:
        return list(csv.DictReader(f))


def file_names(labeller: str = "") -> tuple:
    """(workbook, labels csv) for a labeller; the plain names when there is none."""
    return (f"labels_{labeller}.xlsx", f"labels_{labeller}.csv") if labeller else (XLSX, "labels.csv")


def export(data_dir: Path = DATA, force: bool = False, xlsx: str = XLSX) -> Path:
    """Write a workbook from labels.csv (for a labeller, labels.csv is the blank template)."""
    data_dir = Path(data_dir)
    out = data_dir / xlsx
    if out.exists() and not force:
        raise FileExistsError(f"{out} already exists and may hold your labels. "
                              "Use --force to overwrite it.")
    rows = read_labels(data_dir)
    wb = Workbook()

    ws = wb.active
    ws.title = "labels"
    ws.append([c for c, _ in SHEET_COLUMNS])
    for i, (col, width) in enumerate(SHEET_COLUMNS):
        letter = chr(ord("A") + i)
        ws.column_dimensions[letter].width = width
        ws[f"{letter}1"].font = BOLD
    ws.column_dimensions["A"].hidden = True
    jd_order = list(dict.fromkeys(r["jd_id"] for r in rows))
    for r in rows:
        ws.append([r["pair_id"], r["jd_id"], r["req_idx"], r["requirement"],
                   r["label"], r["evidence_lines"], r.get("notes", "")])
        n = ws.max_row
        shaded = jd_order.index(r["jd_id"]) % 2 == 1  # alternate shading per JD
        for c in range(1, len(SHEET_COLUMNS) + 1):
            cell = ws.cell(n, c)
            cell.alignment = WRAP if c in (4, 7) else TOP
            if shaded:
                cell.fill = SHADE
        ws.cell(n, 6).number_format = "@"  # keep "3; 7" as text
    last = ws.max_row
    dv = DataValidation(type="list", formula1='"' + ",".join(LABELS) + '"', allow_blank=True,
                        showErrorMessage=True, errorTitle="Label",
                        error="Choose " + ", ".join(LABELS[:-1]) + " or " + LABELS[-1] + ".")
    ws.add_data_validation(dv)
    dv.add(f"E2:E{last}")
    ws.freeze_panes = "E2"
    ws.auto_filter.ref = f"A1:G{last}"

    rl = wb.create_sheet("resume_lines")
    rl.append(["line", "text"])
    rl["A1"].font = rl["B1"].font = BOLD
    rl.column_dimensions["A"].width = 6
    rl.column_dimensions["B"].width = 110
    for r in _resume_lines(data_dir):
        rl.append([int(r["line_idx"]), r["line"]])
        rl.cell(rl.max_row, 1).alignment = TOP
        rl.cell(rl.max_row, 2).alignment = WRAP
    rl.freeze_panes = "A2"

    wb.save(out)
    return out


def _cell_text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():  # Excel may turn "3" into 3.0
        v = int(v)
    return str(v).strip()


def import_(data_dir: Path = DATA, xlsx: str = XLSX, out_csv: str = "labels.csv") -> list:
    """Copy label/evidence/notes from the .xlsx into out_csv (rows come from labels.csv).
    Returns problems."""
    data_dir = Path(data_dir)
    rows = read_labels(data_dir)
    by_id = {r["pair_id"]: r for r in rows}
    ws = load_workbook(data_dir / xlsx, read_only=True)["labels"]
    it = ws.iter_rows(values_only=True)
    header = [_cell_text(h) for h in next(it)]
    idx = {name: header.index(name) for name, _ in SHEET_COLUMNS}
    seen = set()
    for values in it:
        pid = _cell_text(values[idx["pair_id"]])
        if not pid:
            continue
        if pid not in by_id:
            raise ValueError(f"Row '{pid}' in {xlsx} is not in labels.csv. "
                             "Was the sheet edited outside the label columns?")
        r = by_id[pid]
        if _cell_text(values[idx["requirement"]]) != r["requirement"]:
            raise ValueError(f"Requirement text for '{pid}' was changed in {xlsx}.")
        r["label"] = _cell_text(values[idx["label"]]).lower()
        r["evidence_lines"] = _cell_text(values[idx["evidence_lines"]]).replace(",", ";")
        r["notes"] = _cell_text(values[idx["notes"]])
        seen.add(pid)
    if seen != set(by_id):
        raise ValueError(f"{len(set(by_id) - seen)} rows are missing from {xlsx}.")
    write_csv(data_dir / out_csv, LABEL_COLUMNS, rows)
    counts = {}
    for r in _resume_lines(data_dir):
        counts[r["resume_id"]] = counts.get(r["resume_id"], 0) + 1
    return validate_labels(read_labels(data_dir, out_csv), counts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("action", choices=["export", "import"])
    ap.add_argument("--force", action="store_true", help="overwrite an existing workbook")
    ap.add_argument("--data", default=str(DATA), help="data folder (default: data)")
    ap.add_argument("--labeller", default="", help="name for a per-labeller workbook and csv")
    args = ap.parse_args(argv)
    data_dir = Path(args.data)
    xlsx, out_csv = file_names(args.labeller)
    if args.action == "export":
        print(f"Wrote {export(data_dir, force=args.force, xlsx=xlsx)}")
        return 0
    problems = import_(data_dir, xlsx, out_csv)
    rows = read_labels(data_dir, out_csv)
    done = sum(r["label"] in LABELS for r in rows)
    print(f"Copied labels into {out_csv}: {done}/{len(rows)} rows labelled.")
    for p in problems[:15]:
        print("  -", p)
    if len(problems) > 15:
        print(f"  ... and {len(problems) - 15} more")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
