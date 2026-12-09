"""
Metrics for gap detection.

Positive class = GAP (the resume does not cover the requirement). A method's
"support" score is high when it thinks the requirement is covered, so the gap
score is simply -support.

Confidence intervals use a CLUSTER bootstrap over JDs: requirements from the
same posting are correlated, so resampling individual rows would make the
intervals look narrower than they really are.
"""
from typing import Callable, Dict, List, Sequence, Tuple

import numpy as np
from sklearn.metrics import average_precision_score


def gap_labels(labels: Sequence[str], partial_is_gap: bool = False) -> np.ndarray:
    gaps = {"missing", "partial"} if partial_is_gap else {"missing"}
    return np.array([lab in gaps for lab in labels], dtype=bool)


def auprc(y_gap: np.ndarray, support: np.ndarray) -> float:
    if y_gap.sum() == 0 or y_gap.sum() == len(y_gap):
        return float("nan")
    return float(average_precision_score(y_gap, -np.asarray(support)))


def prf(y_gap: np.ndarray, support: np.ndarray, threshold: float) -> Dict[str, float]:
    """A requirement is predicted as a gap when its support is below threshold."""
    pred = np.asarray(support) < threshold
    tp = int((pred & y_gap).sum())
    fp = int((pred & ~y_gap).sum())
    fn = int((~pred & y_gap).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f1}


def best_threshold(y_gap: np.ndarray, support: np.ndarray) -> float:
    """Threshold that maximises F1 for gap detection (used on DEV only)."""
    support = np.asarray(support)
    candidates = np.unique(np.concatenate([support, [support.max() + 1e-9]]))
    best_t, best_f1 = candidates[0], -1.0
    for t in candidates:
        f1 = prf(y_gap, support, t)["f1"]
        if f1 > best_f1:
            best_t, best_f1 = t, f1
    return float(best_t)


def evidence_accuracy(pred_line: Sequence[int], gold_lines: Sequence[List[int]],
                      labels: Sequence[str]) -> float:
    """Among covered/partial requirements that have gold evidence, how often the
    best-scoring line is one of the gold lines."""
    hits = [p in g for p, g, lab in zip(pred_line, gold_lines, labels)
            if lab != "missing" and g]
    return float(np.mean(hits)) if hits else float("nan")


def cluster_bootstrap(groups: Sequence[str], stat: Callable[[np.ndarray], float],
                      n_boot: int = 2000, seed: int = 0) -> Tuple[float, float]:
    """95% percentile interval for stat(row_indices), resampling whole groups."""
    groups = np.asarray(groups)
    ids = np.unique(groups)
    rows_by = {g: np.flatnonzero(groups == g) for g in ids}
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(ids, size=len(ids), replace=True)
        v = stat(np.concatenate([rows_by[g] for g in pick]))
        if not np.isnan(v):
            vals.append(v)
    if not vals:
        return float("nan"), float("nan")
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(lo), float(hi)


def paired_delta(groups, y_gap, support_a, support_b, n_boot=2000, seed=0) -> Dict[str, float]:
    """AUPRC(b) - AUPRC(a) with a paired cluster-bootstrap interval, and the
    share of resamples in which b does NOT beat a (a one-sided bootstrap p)."""
    y_gap, sa, sb = map(np.asarray, (y_gap, support_a, support_b))
    delta = auprc(y_gap, sb) - auprc(y_gap, sa)
    groups = np.asarray(groups)
    ids = np.unique(groups)
    rows_by = {g: np.flatnonzero(groups == g) for g in ids}
    rng = np.random.default_rng(seed)
    ds = []
    for _ in range(n_boot):
        idx = np.concatenate([rows_by[g] for g in rng.choice(ids, size=len(ids), replace=True)])
        d = auprc(y_gap[idx], sb[idx]) - auprc(y_gap[idx], sa[idx])
        if not np.isnan(d):
            ds.append(d)
    if not ds:
        return {"delta": delta, "lo": float("nan"), "hi": float("nan"), "p_not_better": float("nan")}
    lo, hi = np.percentile(ds, [2.5, 97.5])
    return {"delta": float(delta), "lo": float(lo), "hi": float(hi),
            "p_not_better": float(np.mean(np.asarray(ds) <= 0))}
