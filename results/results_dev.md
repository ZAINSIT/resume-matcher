# Results: DEV (exploration; thresholds in-sample)

Generated 2026-12-09 09:24 UTC from commit 9be8ea4 (uncommitted changes). Do not edit by hand; rerun `python -m experiment.run_eval --eval dev`.

## Data

- 5 JDs, 1 resume(s), 53 requirement pairs
- Labels: 7 covered, 7 partial, 39 missing (gap rate 74%)
- Split seed 13, test hash `56a2f90adfcc59f0…`

## Gap detection

Primary metric: AUPRC for the gap class, with a 95% cluster-bootstrap interval over JDs (2000 resamples). Threshold for P/R/F1 chosen on dev by F1.

| Method | AUPRC [95% CI] | AUPRC (partial = gap) | Precision | Recall | F1 | Evidence acc. |
|---|---|---|---|---|---|---|
| hybrid_emb_minilm | 0.932 [0.891, 0.972] | 0.984 | 0.826 | 0.974 | 0.894 | 0.429 |
| tfidf_cosine_nosyn | 0.915 [0.889, 0.970] | 0.983 | 0.809 | 0.974 | 0.884 | 0.500 |
| tfidf_coverage | 0.905 [0.811, 0.984] | 0.983 | 0.860 | 0.949 | 0.902 | 0.500 |
| tfidf_cosine **(baseline)** | 0.898 [0.799, 0.975] | 0.984 | 0.792 | 0.974 | 0.874 | 0.429 |
| hybrid_emb_bge_small | 0.898 [0.799, 0.975] | 0.984 | 0.792 | 0.974 | 0.874 | 0.429 |
| bm25 | 0.882 [0.787, 0.950] | 0.979 | 0.750 | 1.000 | 0.857 | 0.500 |
| emb_minilm **(primary)** | 0.875 [0.848, 0.912] | 0.979 | 0.818 | 0.923 | 0.867 | 0.500 |
| emb_bge_small | 0.722 [0.662, 0.854] | 0.837 | 0.736 | 1.000 | 0.848 | 0.429 |

## Difference from the baseline (tfidf_cosine)

Paired cluster bootstrap. `p` = share of resamples where the method does NOT beat the baseline.

| Method | Δ AUPRC [95% CI] | p |
|---|---|---|
| tfidf_coverage | +0.006 [-0.006, +0.032] | 0.256 |
| bm25 | -0.016 [-0.048, -0.002] | 0.982 |
| tfidf_cosine_nosyn | +0.017 [-0.035, +0.125] | 0.332 |
| emb_minilm | -0.023 [-0.076, +0.085] | 0.739 |
| emb_bge_small | -0.176 [-0.256, -0.017] | 0.981 |
| hybrid_emb_minilm | +0.034 [-0.018, +0.145] | 0.263 |
| hybrid_emb_bge_small | +0.000 [+0.000, +0.000] | 1.000 |

## Choices made on dev

- hybrid_emb_minilm: alpha = 0.3 (weight on embeddings)
- hybrid_emb_bge_small: alpha = 0.0 (weight on embeddings)
- Primary embedding model (best dev AUPRC): **emb_minilm**

Errors of the baseline and primary model, with resume text, are in `results/private/errors_dev.csv` (git-ignored) for error analysis.
