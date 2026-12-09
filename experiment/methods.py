"""
Scoring methods compared in the experiment.

Every method takes the requirements of one JD and the lines of one resume and
returns a (n_requirements, n_lines) matrix: higher = the line supports the
requirement more. The harness then takes, per requirement, the best line
(its score is the "support"; its index is the predicted evidence).
"""
import math
from collections import Counter
from typing import Callable, Dict, List

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from resume_matcher.vectorizer import (_STOP_WORDS, TextVectorizer, coverage_matrix,
                                       normalize, similarity_matrix)

Matrix = np.ndarray
Method = Callable[[List[str], List[str]], Matrix]

EMBEDDING_MODELS = {
    "emb_minilm": "sentence-transformers/all-MiniLM-L6-v2",
    "emb_bge_small": "BAAI/bge-small-en-v1.5",
}


def _tfidf(reqs: List[str], lines: List[str], synonyms: bool = True):
    vec = TextVectorizer(normalize_synonyms=synonyms)
    vec.fit(lines + reqs)  # same as the tool: one shared vocabulary
    return vec.transform(reqs), vec.transform(lines)


def tfidf_cosine(reqs, lines) -> Matrix:
    r, l = _tfidf(reqs, lines)
    return similarity_matrix(r, l)


def tfidf_coverage(reqs, lines) -> Matrix:
    r, l = _tfidf(reqs, lines)
    return coverage_matrix(r, l)


def tfidf_cosine_nosyn(reqs, lines) -> Matrix:
    """Ablation: TF-IDF cosine without the hand-written synonym rules."""
    r, l = _tfidf(reqs, lines, synonyms=False)
    return similarity_matrix(r, l)


_bm25_analyzer = TfidfVectorizer(preprocessor=normalize, stop_words=_STOP_WORDS).build_analyzer()


def bm25(reqs, lines, k1: float = 1.2, b: float = 0.75) -> Matrix:
    """Okapi BM25 with the resume's lines as the documents and each requirement
    as the query. Uses the same normalisation and stopwords as TF-IDF so the
    comparison isolates the weighting scheme."""
    docs = [_bm25_analyzer(line) for line in lines]
    n = len(docs)
    avgdl = (sum(len(d) for d in docs) / n) or 1.0
    df = Counter(t for d in docs for t in set(d))
    tfs = [Counter(d) for d in docs]
    out = np.zeros((len(reqs), n))
    for i, req in enumerate(reqs):
        for term in set(_bm25_analyzer(req)):
            if term not in df:
                continue
            idf = math.log((n - df[term] + 0.5) / (df[term] + 0.5) + 1)
            for j, tf in enumerate(tfs):
                f = tf.get(term, 0)
                if f:
                    out[i, j] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(docs[j]) / avgdl))
    return out


_models: Dict[str, object] = {}
_cache: Dict[tuple, np.ndarray] = {}


def embeddings_available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        return True
    except ImportError:
        return False


def _embed(model_name: str, texts: List[str]) -> np.ndarray:
    from sentence_transformers import SentenceTransformer  # optional dependency
    if model_name not in _models:
        _models[model_name] = SentenceTransformer(model_name)
    todo = [t for t in dict.fromkeys(texts) if (model_name, t) not in _cache]
    if todo:
        vecs = _models[model_name].encode(todo, normalize_embeddings=True, show_progress_bar=False)
        for t, v in zip(todo, vecs):
            _cache[(model_name, t)] = v
    return np.stack([_cache[(model_name, t)] for t in texts])


def embedding_method(model_name: str) -> Method:
    def score(reqs, lines) -> Matrix:
        return _embed(model_name, reqs) @ _embed(model_name, lines).T  # cosine (normalised)
    score.__name__ = model_name
    return score


def available_methods(include_embeddings: bool = True) -> Dict[str, Method]:
    methods: Dict[str, Method] = {
        "tfidf_cosine": tfidf_cosine,       # A: baseline (the tool's default)
        "tfidf_coverage": tfidf_coverage,   # B
        "bm25": bm25,                       # C
        "tfidf_cosine_nosyn": tfidf_cosine_nosyn,  # ablation
    }
    if include_embeddings and embeddings_available():
        for key, model in EMBEDDING_MODELS.items():  # D
            methods[key] = embedding_method(model)
    return methods


def hybrid(emb: Matrix, tfidf: Matrix, alpha: float) -> Matrix:
    """E: alpha * embedding + (1 - alpha) * TF-IDF cosine. alpha is tuned on dev."""
    return alpha * emb + (1 - alpha) * tfidf
