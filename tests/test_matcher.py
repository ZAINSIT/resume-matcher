import pytest
from resume_matcher.parser import split_into_chunks, extract_jd_requirements
from resume_matcher.matcher import match_resume_to_jd
from resume_matcher.vectorizer import normalize


def test_split_skips_headers_and_short_lines():
    text = "Requirements:\n- Python backend experience\nSkills\n- Go"
    assert split_into_chunks(text) == ["Python backend experience"]


def test_jd_extraction_ignores_intro_and_benefits():
    jd = ("About this role\nWe are looking for an engineer to join us.\n"
          "Responsibilities\n- Build backend REST APIs\n- Write unit tests daily\n"
          "Benefits\n- Free lunch every single day")
    assert extract_jd_requirements(jd) == ["Build backend REST APIs", "Write unit tests daily"]


def test_jd_extraction_falls_back_without_headers():
    jd = "- Build backend REST APIs\n- Write unit tests daily"
    assert len(extract_jd_requirements(jd)) == 2


def test_normalize_maps_synonyms_to_same_token():
    assert "llm" in normalize("large language model APIs")
    assert "llm" in normalize("LLM API calls")


def test_synonym_requirement_matches_resume():
    report = match_resume_to_jd(
        "- Built LLM API integrations for a mobile app",
        "Requirements\n- Experience integrating large language model APIs",
    )
    assert report.matches[0].score > 0.1
    assert report.gaps == []


def test_unrelated_requirement_is_a_gap_with_no_line():
    report = match_resume_to_jd(
        "- Built backend services in Python",
        "Requirements\n- Experience with Kubernetes orchestration at scale",
    )
    assert len(report.gaps) == 1
    assert report.gaps[0].best_resume_line is None


def test_empty_inputs_raise():
    with pytest.raises(ValueError):
        match_resume_to_jd("", "Requirements\n- Python experience needed")


# ---- Regression tests from real failures found when evaluating on a real JD ----

def test_nosql_requirement_does_not_match_plain_sql_line():
    # "NoSQL" used to be rewritten to "no sql" and falsely matched an SQL line.
    report = match_resume_to_jd(
        "- Strong SQL skills with PostgreSQL databases",
        "Requirements\n- NoSQL: MongoDB, DynamoDB",
    )
    assert report.matches[0].score < report.gap_threshold


def test_list_intro_line_ending_in_colon_is_not_a_requirement():
    jd = "Requirements\n- Advanced Python expertise including:\n- Build REST APIs daily"
    assert extract_jd_requirements(jd) == ["Build REST APIs daily"]


def test_education_line_does_not_satisfy_engineering_practices():
    report = match_resume_to_jd(
        "- Bachelor of Engineering in Computer Science",
        "Requirements\n- Ensure high code quality and best engineering practices",
    )
    assert report.matches[0].score < report.gap_threshold


def test_nlp_acronym_matches_spelled_out_phrase():
    assert "nlp" in normalize("natural language processing") and "nlp" in normalize("NLP")


@pytest.mark.parametrize("scoring", ["cosine", "coverage"])
def test_both_scoring_modes_run(scoring):
    report = match_resume_to_jd("- Built REST APIs in Django", "Requirements\n- Develop REST APIs", scoring=scoring)
    assert 0.0 <= report.matches[0].score <= 1.0


def test_invalid_scoring_raises():
    with pytest.raises(ValueError):
        match_resume_to_jd("- Built REST APIs", "Requirements\n- Develop REST APIs", scoring="bogus")


# --- v2: JD sub-headings (GUIDELINES_v2.md, changes after calibration) -------
from resume_matcher.parser import is_heading


@pytest.mark.parametrize("line", [
    "AI / Machine Learning", "AI Frameworks & Tools", "Required Skills & Qualifications ",
])
def test_calibration_headings_are_detected(line):
    assert is_heading(line)


@pytest.mark.parametrize("line", [
    "Familiarity with LangChain or LlamaIndex.",
    "Node.js, Golang, Java, or Python",
    "Work with structured and unstructured data",
    "Strong proficiency in Java, Python, or Node.js and relevant backend frameworks.",
])
def test_requirements_are_not_headings(line):
    assert not is_heading(line)


_HEADING_JD = ("Key Responsibilities\n- Build backend REST APIs\n\nAI Frameworks & Tools\n\n"
               "- Familiarity with LangChain or LlamaIndex.\nBenefits\n- Free lunch every day")


def test_drop_headings_is_off_by_default_so_v1_rows_never_change():
    assert extract_jd_requirements(_HEADING_JD) == [
        "Build backend REST APIs", "AI Frameworks & Tools", "Familiarity with LangChain or LlamaIndex."]


def test_drop_headings_keeps_section_detection_and_removes_subheadings():
    assert extract_jd_requirements(_HEADING_JD, drop_headings=True) == [
        "Build backend REST APIs", "Familiarity with LangChain or LlamaIndex."]
