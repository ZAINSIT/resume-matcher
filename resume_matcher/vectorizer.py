"""
Converts text chunks into numeric vectors for similarity comparison.

DESIGN NOTE (read before swapping this out):
This v1 uses TF-IDF (term frequency - inverse document frequency) rather than
a neural embedding model (e.g. sentence-transformers, or an OpenAI/Cohere
embeddings API). That's a deliberate starting point, not an oversight:

  - TF-IDF needs no downloaded model and no API key - it runs anywhere,
    instantly, which matters for a tool meant to be run often and cheaply.
  - It's a reasonable BASELINE: matching resumes to JDs often comes down to
    shared vocabulary (skill names, tool names), which TF-IDF captures well.
  - Its real weakness is synonyms/paraphrase: "built REST APIs" vs. "developed
    backend web services" won't score as similar, even though they mean the
    same thing. A real semantic-embedding model would catch that.

The TextVectorizer interface below is intentionally small (fit + transform)
so a real embedding backend can be dropped in later without touching
matcher.py or gap_analysis.py - see README "Future Improvements".
"""
import re
from typing import List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

_GENERIC_WORDS = {
    "experience", "strong", "understanding", "ability", "knowledge", "proficiency",
    "skills", "skill", "using", "including", "working", "good", "excellent", "years",
    "year", "etc", "related", "relevant", "able", "across", "various", "engineering",
}
_STOP_WORDS = list(ENGLISH_STOP_WORDS | _GENERIC_WORDS)


# Stopgap for TF-IDF's synonym blindness: map common equivalent phrasings to one
# canonical token BEFORE vectorizing (display text is never altered). This is a
# small hand-written list, not real semantic understanding - the proper fix is
# a neural embedding model (see README "Future Improvements").
_NORMALIZATIONS = [
    (r"\blarge language models?\b|\bllms?\b|\bgpt\b|\bchatgpt\b", " llm "),
    (r"\bretrieval[- ]augmented generation\b|\brag\b", " rag "),
    (r"\bgenerative ai\b|\bgen ?ai\b|\bgenai\b", " genai "),
    (r"\bnlp\b|\bnatural language processing\b", " nlp "),
    (r"\bcomputer vision\b", " computervision "),
    (r"\brestful\b|\brest apis?\b|\brest services?\b", " restapi "),
    (r"\bapis?\b|\bweb services?\b", " api "),
    # NoSQL must be handled BEFORE the SQL rule, and every rule needs word
    # boundaries - without them "NoSQL" was being rewritten to "no sql" and
    # falsely matching a resume's SQL line.
    (r"\bno-?sql\b|\bmongodb\b|\bdynamodb\b|\bcassandra\b|\bredis\b", " nosql "),
    (r"\bpostgres(?:ql)?\b|\bmysql\b|\bsqlite\b|\brelational databases?\b|\brdbms\b|\bsql\b", " sql "),
    (r"\bvector (?:databases?|db|stores?)\b|\bchroma(?:db)?\b|\bfaiss\b|\bpinecone\b", " vectordb "),
    (r"\bembeddings?\b|\bsemantic search\b", " embedding "),
    (r"\bdocker(?:ized)?\b|\bcontainer(?:s|ized|ised|ization)?\b|\bkubernetes\b|\bk8s\b", " container "),
    (r"\bunit tests?\b|\btesting\b|\btests?\b|\btest cases?\b", " testing "),
    (r"\bcode reviews?\b|\bpeer reviews?\b", " codereview "),
    (r"\baws\b|\bamazon web services\b|\bazure\b|\bgcp\b|\bgoogle cloud\b|\bcloud infrastructure\b", " cloud "),
    (r"\bcommunication\b|\bcollaborat\w*|\bstakeholders?\b|\bcross-functional\b|\bteamwork\b", " collaboration "),
    (r"\bobject[- ]oriented(?: programming)?\b|\boop\b", " oop "),
    (r"\bdata structures?(?: (?:and|&) algorithms?)?\b|\bdsa\b", " dsa "),
    (r"\basyncio\b|\bthreading\b|\bmultithreading\b|\bmultiprocessing\b|\bconcurren\w*\b|\bparallel (?:programming|processing)\b|\basynchronous\b", " concurrency "),
    (r"\bmodel evaluation\b|\bevaluat\w*\b|\bprecision\b|\brecall\b|\bf1\b|\broc\b|\bauc\b", " evaluation "),
    (r"\bhyper-?parameters?\b|\btuning\b|\btuned\b", " tuning "),
    (r"\bdata preprocessing\b|\bdata cleaning\b|\bfeature engineering\b|\beda\b|\bexploratory data analysis\b", " datapreparation "),
]
_NORMALIZATIONS = [(re.compile(p, re.IGNORECASE), r) for p, r in _NORMALIZATIONS]


def normalize(text: str) -> str:
    text = text.lower()
    for pattern, replacement in _NORMALIZATIONS:
        text = pattern.sub(replacement, text)
    return text


class TextVectorizer:
    """Thin wrapper so the rest of the codebase doesn't depend on sklearn
    directly - swapping in a different embedding backend later only means
    rewriting this one class."""

    def __init__(self, normalize_synonyms: bool = True):
        # normalize_synonyms=False exists for the ablation in EXPERIMENT.md:
        # it measures how much the hand-written synonym rules actually help.
        self._vectorizer = TfidfVectorizer(
            preprocessor=normalize if normalize_synonyms else str.lower,
            stop_words=_STOP_WORDS,
            ngram_range=(1, 2),  # capture two-word technical terms, e.g. "REST APIs"
        )
        self._fitted = False

    def fit(self, corpus: List[str]) -> None:
        self._vectorizer.fit(corpus)
        self._fitted = True

    def transform(self, texts: List[str]) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("TextVectorizer.fit() must be called before transform()")
        return self._vectorizer.transform(texts).toarray()


def similarity_matrix(vectors_a: np.ndarray, vectors_b: np.ndarray) -> np.ndarray:
    """Cosine similarity between every row of A and every row of B.
    Returns a (len(A), len(B)) matrix of scores in [0, 1] (TF-IDF vectors
    are non-negative, so cosine similarity here never goes negative)."""
    return cosine_similarity(vectors_a, vectors_b)


def coverage_matrix(requirement_vectors: np.ndarray, line_vectors: np.ndarray) -> np.ndarray:
    """
    Asymmetric "how much of this requirement does this resume line contain?"

    For each (requirement, line) pair: the TF-IDF weight of the requirement's
    terms that also appear in the line, divided by the requirement's total
    weight. Result in [0, 1].

    Why not just cosine similarity? Cosine penalizes length mismatch: a long
    resume line full of unrelated words gets diluted, and a long requirement
    ("Develop scalable REST APIs to support AI-driven services") scores low
    against a short line that does contain REST APIs. The question here is one
    directional - "is the requirement covered?" - so a one-directional measure
    fits better.
    """
    present = (line_vectors > 0).astype(float)
    totals = requirement_vectors.sum(axis=1, keepdims=True)
    totals[totals == 0] = 1.0
    return (requirement_vectors @ present.T) / totals
