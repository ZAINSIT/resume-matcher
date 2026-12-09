# Results: TEST (pre-registered)

Generated 2026-12-09 09:28 UTC from commit 9be8ea4 (uncommitted changes). Do not edit by hand; rerun `python -m experiment.run_eval --eval test`.

## Data

- 7 JDs, 1 resume(s), 133 requirement pairs
- Labels: 32 covered, 25 partial, 76 missing (gap rate 57%)
- Split seed 13, test hash `56a2f90adfcc59f0…`

## Gap detection

Primary metric: AUPRC for the gap class, with a 95% cluster-bootstrap interval over JDs (2000 resamples). Threshold for P/R/F1 chosen on dev by F1.

| Method | AUPRC [95% CI] | AUPRC (partial = gap) | Precision | Recall | F1 | Evidence acc. |
|---|---|---|---|---|---|---|
| hybrid_emb_minilm | 0.840 [0.697, 0.917] | 0.891 | 0.759 | 0.789 | 0.774 | 0.632 |
| tfidf_cosine_nosyn | 0.836 [0.687, 0.935] | 0.890 | 0.709 | 0.961 | 0.816 | 0.561 |
| tfidf_cosine **(baseline)** | 0.835 [0.679, 0.934] | 0.889 | 0.685 | 0.974 | 0.804 | 0.526 |
| hybrid_emb_bge_small | 0.835 [0.679, 0.934] | 0.889 | 0.685 | 0.974 | 0.804 | 0.526 |
| emb_minilm **(primary)** | 0.813 [0.633, 0.910] | 0.867 | 0.833 | 0.658 | 0.735 | 0.561 |
| bm25 | 0.813 [0.658, 0.912] | 0.881 | 0.585 | 1.000 | 0.738 | 0.509 |
| tfidf_coverage | 0.808 [0.662, 0.918] | 0.878 | 0.714 | 0.855 | 0.778 | 0.596 |
| emb_bge_small | 0.749 [0.558, 0.868] | 0.832 | 0.643 | 0.974 | 0.775 | 0.386 |

## Difference from the baseline (tfidf_cosine)

Paired cluster bootstrap. `p` = share of resamples where the method does NOT beat the baseline.

| Method | Δ AUPRC [95% CI] | p |
|---|---|---|
| tfidf_coverage | -0.028 [-0.063, +0.012] | 0.889 |
| bm25 | -0.023 [-0.056, +0.018] | 0.902 |
| tfidf_cosine_nosyn | +0.001 [-0.012, +0.028] | 0.439 |
| emb_minilm | -0.022 [-0.104, +0.040] | 0.814 |
| emb_bge_small | -0.086 [-0.170, -0.026] | 0.999 |
| hybrid_emb_minilm | +0.005 [-0.031, +0.028] | 0.464 |
| hybrid_emb_bge_small | +0.000 [+0.000, +0.000] | 1.000 |

## Choices made on dev

- hybrid_emb_minilm: alpha = 0.3 (weight on embeddings)
- hybrid_emb_bge_small: alpha = 0.0 (weight on embeddings)
- Primary embedding model (best dev AUPRC): **emb_minilm**

Errors of the baseline and primary model, with resume text, are in `results/private/errors_test.csv` (git-ignored) for error analysis.
