"""Tests for the evaluation harness, on a tiny synthetic dataset (TF-IDF methods only)."""
import csv
import json

import numpy as np
import pytest

from experiment import metrics
from experiment.data import ENCODING, read_labels
from experiment.methods import bm25, tfidf_cosine, tfidf_cosine_nosyn
from experiment.prepare_labels import prepare
from experiment.run_eval import run
from experiment.split import make_split, verify

RESUME = """- Built REST APIs in Python with Django
- Deployed services with Docker on AWS
- Wrote unit tests with pytest for every feature
- Built an LLM-powered chatbot for customer support
"""

JDS = {
    "jd_a": "Requirements\n- Experience building REST APIs\n- Knowledge of Kubernetes clusters\n",
    "jd_b": "Requirements\n- Strong Python programming skills\n- Experience with Rust systems code\n",
    "jd_c": "Requirements\n- Containerize services using Docker\n- Design mobile apps in Swift\n",
    "jd_d": "Requirements\n- Write automated unit tests\n- Manage Oracle database clusters\n",
    "jd_e": "Requirements\n- Build chatbots with large language models\n- Lead a team of designers\n",
}
# Gold labels: first requirement of each JD is covered (with its evidence line), second is a gap.
GOLD = {"jd_a": ("covered", "0"), "jd_b": ("covered", "0"), "jd_c": ("covered", "1"),
        "jd_d": ("covered", "2"), "jd_e": ("covered", "3")}


def _make_data(tmp_path):
    (tmp_path / "jds").mkdir()
    (tmp_path / "resumes").mkdir()
    for jid, text in JDS.items():
        (tmp_path / "jds" / f"{jid}.txt").write_text(text, encoding="utf-8")
    (tmp_path / "resumes" / "me.txt").write_text(RESUME, encoding="utf-8")
    return tmp_path


def _fill_labels(data):
    path = data / "labels.csv"
    with open(path, newline="", encoding=ENCODING) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r["req_idx"] == "0":
            r["label"], r["evidence_lines"] = GOLD[r["jd_id"]]
        else:
            r["label"], r["evidence_lines"] = "missing", ""
    with open(path, "w", newline="", encoding=ENCODING) as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def labelled(tmp_path):
    data = _make_data(tmp_path)
    prepare(data)
    _fill_labels(data)
    return data


def test_prepare_creates_one_row_per_requirement(tmp_path):
    data = _make_data(tmp_path)
    stats = prepare(data)
    assert stats["rows"] == 10 and stats["resume_lines"] == 4
    assert all(r["label"] == "" for r in read_labels(data))


def _write_pairs(data, pairs):
    (data / "pairs.csv").write_text(
        "jd_id,resume_id\n" + "".join(f"{j},{r}\n" for j, r in pairs), encoding=ENCODING)


def test_prepare_with_pairs_only_writes_listed_pairs(tmp_path):
    data = _make_data(tmp_path)
    (data / "resumes" / "other.txt").write_text(RESUME, encoding="utf-8")
    _write_pairs(data, [("jd_a", "me"), ("jd_b", "other")])
    stats = prepare(data)
    rows = read_labels(data)
    assert stats["pairs"] == 2 and stats["rows"] == 4
    assert {(r["jd_id"], r["resume_id"]) for r in rows} == {("jd_a", "me"), ("jd_b", "other")}


def test_prepare_without_pairs_uses_every_combination(tmp_path):
    data = _make_data(tmp_path)
    (data / "resumes" / "other.txt").write_text(RESUME, encoding="utf-8")
    assert prepare(data)["pairs"] == 10


@pytest.mark.parametrize("pairs, msg", [
    ([("jd_z", "me")], "unknown jd_id"),
    ([("jd_a", "nobody")], "unknown resume_id"),
    ([("jd_a", "me"), ("jd_a", "me")], "duplicate"),
])
def test_prepare_rejects_bad_pairs(tmp_path, pairs, msg):
    data = _make_data(tmp_path)
    _write_pairs(data, pairs)
    with pytest.raises(ValueError, match=msg):
        prepare(data)


def test_prepare_keeps_existing_labels(labelled):
    stats = prepare(labelled)
    assert stats["kept_labels"] == 10
    assert {r["label"] for r in read_labels(labelled)} == {"covered", "missing"}


def test_split_refuses_unfinished_labels(tmp_path):
    data = _make_data(tmp_path)
    prepare(data)
    with pytest.raises(ValueError, match="Finish labelling"):
        make_split(data)


def test_split_is_by_jd_and_deterministic(labelled):
    s1 = make_split(labelled, seed=1)
    s2 = make_split(labelled, seed=1, force=True)
    assert s1 == s2
    assert not set(s1["dev"]) & set(s1["test"])
    assert sorted(s1["dev"] + s1["test"]) == sorted(JDS)


def test_split_will_not_silently_overwrite(labelled):
    make_split(labelled)
    with pytest.raises(FileExistsError):
        make_split(labelled)


def test_verify_detects_changed_test_label(labelled):
    split = make_split(labelled)
    assert verify(labelled) == []
    test_jd = split["test"][0]
    path = labelled / "labels.csv"
    text = path.read_text(encoding=ENCODING)
    first_row = next(l for l in text.splitlines() if l.startswith(f"{test_jd}|me|0"))
    path.write_text(text.replace(first_row, first_row.replace("covered", "partial")), encoding=ENCODING)
    assert any("changed" in p for p in verify(labelled))


def test_run_eval_writes_report_and_logs_test_runs(labelled, tmp_path):
    make_split(labelled)
    out = tmp_path / "results"
    report = run(labelled, "dev", out, n_boot=50, include_embeddings=False)
    assert "tfidf_cosine" in report.read_text(encoding="utf-8")
    run(labelled, "test", out, n_boot=50, include_embeddings=False)
    assert (out / "TEST_RUNS.md").read_text(encoding="utf-8").count("UTC, commit") == 1
    assert (out / "private" / "errors_test.csv").exists()
    # Committed predictions must not contain resume text.
    preds = (out / "predictions_test.csv").read_text(encoding=ENCODING)
    assert "Django" not in preds


def test_auprc_perfect_and_inverted():
    y = np.array([True, True, False, False])
    assert metrics.auprc(y, np.array([0.0, 0.1, 0.8, 0.9])) == pytest.approx(1.0)
    assert metrics.auprc(y, np.array([0.9, 0.8, 0.1, 0.0])) < 0.6


def test_best_threshold_separates_clean_data():
    y = np.array([True, True, False, False])
    support = np.array([0.05, 0.1, 0.6, 0.9])
    t = metrics.best_threshold(y, support)
    assert metrics.prf(y, support, t)["f1"] == pytest.approx(1.0)


def test_cluster_bootstrap_interval_contains_estimate():
    rng = np.random.default_rng(0)
    groups = np.repeat(np.arange(10), 5).astype(str)
    y = rng.random(50) < 0.4
    s = np.where(y, rng.random(50) * 0.5, 0.3 + rng.random(50) * 0.7)
    est = metrics.auprc(y, s)
    lo, hi = metrics.cluster_bootstrap(groups, lambda i: metrics.auprc(y[i], s[i]), n_boot=300)
    assert lo <= est <= hi


def test_evidence_accuracy_ignores_missing_rows():
    acc = metrics.evidence_accuracy([0, 1, 2], [[0], [3], []], ["covered", "partial", "missing"])
    assert acc == pytest.approx(0.5)


def test_bm25_prefers_line_with_query_terms():
    m = bm25(["build rest apis"], ["Built REST APIs in Django", "Cooked dinner for friends"])
    assert m[0, 0] > m[0, 1] == 0


def test_synonym_ablation_loses_synonym_match():
    reqs, lines = ["large language model experience"], ["Built LLM chatbot"]
    assert tfidf_cosine(reqs, lines)[0, 0] > tfidf_cosine_nosyn(reqs, lines)[0, 0]


def test_workbook_round_trip(tmp_path):
    from openpyxl import load_workbook
    from experiment.workbook import export, import_
    data = _make_data(tmp_path)
    prepare(data)
    path = export(data)
    with pytest.raises(FileExistsError):
        export(data)
    wb = load_workbook(path)
    ws = wb["labels"]
    for row in range(2, ws.max_row + 1):
        covered = ws.cell(row, 3).value == 0
        ws.cell(row, 5).value = "covered" if covered else "missing"
        ws.cell(row, 6).value = 1.0 if covered else None  # Excel-style number
    wb.save(path)
    assert import_(data) == []
    rows = read_labels(data)
    assert {r["label"] for r in rows} == {"covered", "missing"}
    assert all(r["evidence_lines"] == "1" for r in rows if r["label"] == "covered")


def test_error_summary_counts_by_category():
    from experiment.error_analysis import summarize
    errs = [
        {"method": "tfidf_cosine", "pair_id": "a|me|0", "error": "false gap", "error_category": "synonym"},
        {"method": "emb_minilm", "pair_id": "a|me|0", "error": "missed gap", "error_category": "exact-term needed"},
        {"method": "emb_minilm", "pair_id": "b|me|1", "error": "missed gap", "error_category": ""},
    ]
    md = summarize(errs, "test")
    assert "| synonym | false gap | 1 | 0 |" in md
    assert "(2/3 categorised)" in md and "both methods were wrong: 1" in md


def test_agreement_sample_is_blind_and_kappa_is_perfect_on_copy(labelled, tmp_path, monkeypatch):
    import experiment.agreement as ag
    monkeypatch.setattr(ag, "RESULTS", tmp_path / "res")
    (tmp_path / "res").mkdir()
    path = ag.sample(labelled, frac=0.4)
    with open(path, newline="", encoding=ENCODING) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 4 and "label" not in rows[0]
    gold = {r["pair_id"]: r for r in read_labels(labelled)}
    with open(labelled / ag.SECOND, "w", newline="", encoding=ENCODING) as f:
        w = csv.writer(f)
        w.writerow(["pair_id", "label", "evidence_lines", "notes"])
        for r in rows:
            w.writerow([r["pair_id"], gold[r["pair_id"]]["label"], "", ""])
    md = ag.score(labelled).read_text(encoding="utf-8")
    assert "| Raw agreement, 3 labels | 100% |" in md


# ---- v2: the n/a label and the calibration round ----

def test_na_label_is_valid_but_takes_no_evidence():
    from experiment.data import validate_labels
    row = {"pair_id": "a|me|0", "resume_id": "me", "label": "n/a", "evidence_lines": ""}
    assert validate_labels([row], {"me": 4}) == []
    assert "no evidence" in validate_labels([{**row, "evidence_lines": "1"}], {"me": 4})[0]


def test_run_eval_excludes_na_rows(labelled, tmp_path):
    # Add a third, unassessable requirement to every JD and label it n/a.
    for jid, text in JDS.items():
        (labelled / "jds" / f"{jid}.txt").write_text(text + "- Must be based in Dubai office\n",
                                                     encoding="utf-8")
    prepare(labelled)
    path = labelled / "labels.csv"
    with open(path, newline="", encoding=ENCODING) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r["req_idx"] == "2":
            r["label"] = "n/a"
    with open(path, "w", newline="", encoding=ENCODING) as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    make_split(labelled)
    out = tmp_path / "results"
    report = run(labelled, "test", out, n_boot=50, include_embeddings=False).read_text(encoding="utf-8")
    assert "5 rows labelled n/a (not assessable) were excluded" in report
    preds = (out / "predictions_test.csv").read_text(encoding=ENCODING)
    assert "n/a" not in preds and "|me|2" not in preds


def test_v2_agreement_reports_with_and_without_na():
    from experiment.agreement import compare_tables
    a = ["covered", "missing", "n/a", "partial", "missing"]
    b = ["covered", "missing", "covered", "partial", "missing"]
    md = "\n".join(compare_tables(a, b, "A", "B"))
    assert "| Raw agreement, 4 labels incl. n/a | 5 | 80% |" in md
    assert "| n/a: marked by A / by B / by both | 5 | 1 / 0 / 0 |" in md
    assert "| Raw agreement, 3 labels, n/a rows removed | 4 | 100% |" in md
    assert "| Cohen's kappa, 3 labels, n/a rows removed | 4 | 1.00 |" in md


def test_calibration_prepare_and_compare(tmp_path):
    from openpyxl import load_workbook
    from experiment import calibration as cal
    data = _make_data(tmp_path)
    s = cal.prepare(data, n=4, labellers=("a", "b"))
    assert s["all_rows"] == 10 and s["sampled"] == 4
    assert len(read_labels(data)) == 4 and all(r["label"] == "" for r in read_labels(data))
    with pytest.raises(FileExistsError):
        cal.prepare(data, n=4, labellers=("a", "b"))
    for name, first in (("a", "covered"), ("b", "n/a")):
        path = data / f"labels_{name}.xlsx"
        wb = load_workbook(path)
        ws = wb["labels"]
        for row in range(2, ws.max_row + 1):
            ws.cell(row, 5).value = first if row == 2 else "missing"
            ws.cell(row, 6).value = "1" if row == 2 and first == "covered" else None
        wb.save(path)
    report = cal.compare(data, ("a", "b")).read_text(encoding="utf-8")
    assert "## Disagreements (1)" in report
    assert "**a: covered**. Evidence: [1] Deployed services with Docker on AWS" in report
    assert "| n/a: marked by a / by b / by both | 4 | 0 / 1 / 0 |" in report


def test_stratified_sample_spreads_over_jds():
    from experiment.calibration import stratified_sample
    rows = [{"jd_id": j, "req_idx": i, "pair_id": f"{j}|me|{i}"}
            for j, n in (("big", 26), ("small", 7), ("mid", 20)) for i in range(n)]
    pick = stratified_sample(rows, 20, seed=13)
    count = {j: sum(r["jd_id"] == j for r in pick) for j in ("big", "small", "mid")}
    assert count == {"big": 10, "small": 3, "mid": 7}
    assert pick == stratified_sample(rows, 20, seed=13)
