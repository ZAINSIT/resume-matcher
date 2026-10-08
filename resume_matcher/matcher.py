"""
Core matching logic: for each job-description requirement, find the resume
line that best supports it, and score how well it's covered overall.
"""
from dataclasses import dataclass
from typing import List, Optional
from .parser import split_into_chunks, extract_jd_requirements
from .vectorizer import TextVectorizer, similarity_matrix, coverage_matrix

# Default gap thresholds per scoring method. These are STARTING POINTS, not
# calibrated values - the two methods produce differently-scaled numbers, and
# neither threshold has been validated against labeled data yet (README: Evaluation).
DEFAULT_THRESHOLDS = {"cosine": 0.10, "coverage": 0.30}


@dataclass
class RequirementMatch:
    requirement: str
    best_resume_line: Optional[str]  # None when nothing in the resume relates at all
    score: float  # 0.0 - 1.0, higher = better match


@dataclass
class MatchReport:
    overall_score: float
    matches: List[RequirementMatch]
    gap_threshold: float
    scoring: str = "cosine"

    @property
    def coverage(self) -> float:
        """Share of JD requirements with a strong-enough match (headline number)."""
        return len(self.strong_matches) / len(self.matches) if self.matches else 0.0

    @property
    def gaps(self) -> List[RequirementMatch]:
        return [m for m in self.matches if m.score < self.gap_threshold]

    @property
    def strong_matches(self) -> List[RequirementMatch]:
        return [m for m in self.matches if m.score >= self.gap_threshold]


def match_resume_to_jd(resume_text: str, jd_text: str,
                       gap_threshold: Optional[float] = None,
                       scoring: str = "cosine") -> MatchReport:
    """
    Compare a resume against a job description.

    scoring:
      "cosine"   - symmetric TF-IDF cosine similarity. Penalizes length mismatch,
                   so long requirements score low even against a good line.
      "coverage" - asymmetric: share of the requirement's weighted terms found in
                   the resume line. Better suited to "is this requirement covered?"
                   but over-weights generic verbs ("design", "build").
    Neither is proven better yet - compare both on labeled examples.
    """
    if scoring not in DEFAULT_THRESHOLDS:
        raise ValueError(f"scoring must be one of {list(DEFAULT_THRESHOLDS)}")
    if gap_threshold is None:
        gap_threshold = DEFAULT_THRESHOLDS[scoring]

    resume_chunks = split_into_chunks(resume_text)
    jd_chunks = extract_jd_requirements(jd_text)

    if not resume_chunks:
        raise ValueError("No usable lines found in the resume text.")
    if not jd_chunks:
        raise ValueError("No usable lines found in the job description text.")

    # Fit on BOTH documents so resume and JD share one vocabulary space.
    vectorizer = TextVectorizer()
    vectorizer.fit(resume_chunks + jd_chunks)
    resume_vectors = vectorizer.transform(resume_chunks)
    jd_vectors = vectorizer.transform(jd_chunks)

    cosine = similarity_matrix(jd_vectors, resume_vectors)   # (n_jd, n_resume)
    coverage = coverage_matrix(jd_vectors, resume_vectors)
    primary, secondary = (cosine, coverage) if scoring == "cosine" else (coverage, cosine)

    matches = []
    for i, requirement in enumerate(jd_chunks):
        best_j = (primary[i] + 1e-3 * secondary[i]).argmax()
        score = float(primary[i][best_j])
        matches.append(RequirementMatch(
            requirement=requirement,
            # score 0 = no shared vocabulary; argmax would just return the first
            # resume line, which is misleading, so report None instead.
            best_resume_line=resume_chunks[best_j] if score > 0 else None,
            score=score,
        ))

    overall = sum(m.score for m in matches) / len(matches)
    return MatchReport(overall_score=overall, matches=matches,
                       gap_threshold=gap_threshold, scoring=scoring)
