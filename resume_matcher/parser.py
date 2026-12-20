"""
Splits raw resume and job-description text into comparable chunks.

Resume -> individual bullet points / lines (the unit we want to say "this is
your strongest evidence for requirement X").

Job description -> individual requirement/responsibility lines, with obvious
boilerplate (headers like "Responsibilities:", empty lines) filtered out.
"""
import re
from typing import List

# Lines that are just section headers / boilerplate, not real content, and
# shouldn't be scored as "requirements" on their own.
_BOILERPLATE_PATTERNS = [
    r"^(responsibilities|requirements|qualifications|about (the|this)|basic|preferred)\s*:?\s*$",
    r"^(role|position|summary|overview)\s*:?\s*$",
]
_boilerplate_re = re.compile("|".join(_BOILERPLATE_PATTERNS), re.IGNORECASE)


def _clean_line(line: str) -> str:
    """Strip leading bullet characters (-, *, •) and surrounding whitespace."""
    line = line.strip()
    line = re.sub(r"^[-*•\u2022]\s*", "", line)
    return line.strip()


def split_into_chunks(text: str, min_words: int = 3) -> List[str]:
    """
    Split raw text into non-trivial lines.

    min_words filters out very short fragments (e.g. a lone "Skills" header)
    that would otherwise get treated as a comparable unit.
    """
    chunks = []
    for raw_line in text.splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue
        if _boilerplate_re.match(line):
            continue
        if line.endswith(":"):  # list intro like "Advanced Python expertise including:"
            continue
        if len(line.split()) < min_words:
            continue
        chunks.append(line)
    return chunks


def load_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# --- Section-aware JD parsing ------------------------------------------------
_REQ_HEADER_RE = re.compile(
    r"^(key\s+)?(job\s+)?(responsibilities|requirements|qualifications|"
    r"what you('|\u2019)?ll do|what we('|\u2019)?re looking for|"
    r"basic qualifications|preferred qualifications|minimum qualifications|"
    r"must[- ]have|nice[- ]to[- ]have|skills)\s*:?\s*$",
    re.IGNORECASE,
)
_OTHER_HEADER_RE = re.compile(
    r"^(about.*|benefits|perks|why (join|us).*|compensation|salary|"
    r"how to apply|our (team|mission|values)|equal opportunity.*)\s*:?\s*$",
    re.IGNORECASE,
)


_HEADING_CONNECTORS = {"&", "/", "-", "and", "of", "for", "the", "to", "in", "or"}


def is_heading(line: str, max_words: int = 5) -> bool:
    """
    True for a short Title-Case line with no punctuation, such as
    "AI / Machine Learning", "AI Frameworks & Tools" or
    "Required Skills & Qualifications": a sub-heading inside a JD, not a
    requirement. Sentences, lists with commas and anything with a lower-case
    content word are kept.
    """
    line = _clean_line(line)
    words = line.split()
    if not words or len(words) > max_words:
        return False
    if re.search(r"[.,;:!?()]", line):
        return False
    content = [w for w in words if w.lower() not in _HEADING_CONNECTORS]
    return bool(content) and all(w[0].isupper() for w in content)


def extract_jd_requirements(text: str, min_words: int = 3, drop_headings: bool = False) -> List[str]:
    """
    Pull out only the lines that sit under Responsibilities / Requirements /
    Qualifications-style headers, ignoring intro narrative ("We are looking
    for...") and sections like Benefits or About Us.

    Falls back to split_into_chunks() if no recognizable headers are found
    (e.g. a JD pasted as a plain list of bullets).

    drop_headings=True also removes sub-headings (see is_heading). It is off by
    default so the v1 study's frozen rows and indices never change; the v2
    labelling data turns it on (GUIDELINES_v2.md, changes after calibration).
    """
    if drop_headings:
        # Filter after extraction, so section headers the parser relies on
        # ("Key Responsibilities") still open their sections.
        return [r for r in extract_jd_requirements(text, min_words) if not is_heading(r)]
    requirements, in_section, found_header = [], False, False
    for raw_line in text.splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue
        if _REQ_HEADER_RE.match(line):
            in_section, found_header = True, True
            continue
        if _OTHER_HEADER_RE.match(line):
            in_section = False
            continue
        if in_section and len(line.split()) >= min_words and not line.endswith(":"):
            requirements.append(line)
    return requirements if found_header and requirements else split_into_chunks(text, min_words)
