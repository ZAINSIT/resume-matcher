"""
Loading and saving the labelled dataset.

Layout (all under one data directory, default ./data):

    jds/<jd_id>.txt            one job description per file (plain text)
    resumes/<resume_id>.txt    one resume per file (git-ignored: personal data)
    labels.csv                 one row per (JD requirement, resume) pair
    resume_lines.csv           resume lines with their index, for labelling (git-ignored)
    split.json                 the committed dev/test split

The resume lines and JD requirements are produced by the SAME parser functions
the tool uses, so line indexes in labels.csv refer to exactly the lines the
methods score.
"""
import csv
from pathlib import Path
from typing import Dict, List

from resume_matcher.parser import extract_jd_requirements, split_into_chunks

# The three labels of v1, ordered from best to worst support.
ORDINAL = ("covered", "partial", "missing")
# v2 adds "n/a": the requirement cannot be judged from any resume (GUIDELINES_v2.md,
# section 3). n/a rows are dropped before any method is evaluated.
NA = "n/a"
LABELS = ORDINAL + (NA,)
LABEL_COLUMNS = ["pair_id", "jd_id", "resume_id", "req_idx", "requirement",
                 "label", "evidence_lines", "notes"]
# utf-8-sig so the CSVs open cleanly in Excel and still round-trip in Python.
ENCODING = "utf-8-sig"


def _read_texts(folder: Path) -> Dict[str, str]:
    if not folder.is_dir():
        raise FileNotFoundError(f"Missing folder: {folder}")
    texts = {p.stem: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.txt"))}
    if not texts:
        raise FileNotFoundError(f"No .txt files in {folder}")
    return texts


def load_jds(data_dir: Path) -> Dict[str, str]:
    return _read_texts(Path(data_dir) / "jds")


def load_resumes(data_dir: Path) -> Dict[str, str]:
    return _read_texts(Path(data_dir) / "resumes")


def resume_lines(resume_text: str) -> List[str]:
    return split_into_chunks(resume_text)


def jd_requirements(jd_text: str, drop_headings: bool = False) -> List[str]:
    """drop_headings is False for the frozen v1 study and True for v2 data."""
    return extract_jd_requirements(jd_text, drop_headings=drop_headings)


def read_labels(data_dir: Path, filename: str = "labels.csv") -> List[dict]:
    path = Path(data_dir) / filename
    with open(path, newline="", encoding=ENCODING) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["req_idx"] = int(r["req_idx"])
        r["label"] = (r.get("label") or "").strip().lower()
        r["evidence_lines"] = (r.get("evidence_lines") or "").strip()
    return rows


def write_csv(path: Path, columns: List[str], rows: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding=ENCODING) as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_evidence(value: str) -> List[int]:
    """'3; 7' -> [3, 7]. Blank -> []."""
    return [int(x) for x in value.replace(",", ";").split(";") if x.strip()]


def validate_labels(rows: List[dict], resume_line_counts: Dict[str, int]) -> List[str]:
    """Return a list of problems (empty if the labels are complete and valid)."""
    problems = []
    for r in rows:
        where = f"{r['pair_id']}"
        if r["label"] not in LABELS:
            problems.append(f"{where}: label must be one of {LABELS}, got '{r['label']}'")
            continue
        try:
            lines = parse_evidence(r["evidence_lines"])
        except ValueError:
            problems.append(f"{where}: evidence_lines must be line numbers like '3' or '3; 7'")
            continue
        n = resume_line_counts.get(r["resume_id"])
        if n is None:
            problems.append(f"{where}: unknown resume '{r['resume_id']}'")
        elif any(i < 0 or i >= n for i in lines):
            problems.append(f"{where}: evidence line out of range (resume has {n} lines)")
        if r["label"] in ("missing", NA) and lines:
            problems.append(f"{where}: a '{r['label']}' requirement should have no evidence lines")
    return problems
