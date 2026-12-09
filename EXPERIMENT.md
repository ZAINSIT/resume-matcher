# Experiment: do embeddings beat TF-IDF at finding resume gaps?

**Status:** pre-registered on 2026-12-09, committed together with
`data/split.json` and `data/labels.csv` **before** any method was run on the test
split. Anything changed after that commit is listed under *Deviations* at the
bottom, with the reason.

**Data at registration:** 12 JDs (5 dev, 7 test), 1 resume, 186 labelled
requirements (115 missing, 38 covered, 32 partial), all labelled by me before
any method's scores were seen. Test SHA-256 is in `data/split.json`.

## Question

For each requirement in a job description, the tool decides whether the resume
covers it or whether it is a gap. The current method is TF-IDF cosine similarity
with hand-written synonym rules. **Do sentence-embedding models detect gaps more
accurately, and where does each approach fail?**

## Hypotheses

- **H1 (primary).** The best embedding model (chosen on dev) has a higher gap
  AUPRC than TF-IDF cosine on the test split. Supported if the paired
  cluster-bootstrap 95% interval for the difference is entirely above 0.
- **H2.** A hybrid of embeddings and TF-IDF (weight chosen on dev) is at least as
  good as the best single method. Exact skill names (e.g. "Kubernetes") are
  where keyword matching should still help.
- **H3.** The hand-written synonym rules improve TF-IDF (ablation: TF-IDF
  without them scores lower).
- **H4.** TF-IDF "coverage" scoring is not better than TF-IDF cosine. (An
  earlier informal check on one JD found it worse.)

Only H1 is the confirmatory test. H2 to H4 are reported but treated as secondary.

## Data

- **Job descriptions:** 12 to 15 real postings across backend, full-stack,
  ML/AI, data and applied-scientist roles, saved as plain text in `data/jds/`.
- **Resumes:** mine, plus others only with the owner's permission. Stored in
  `data/resumes/`, which is git-ignored.
- **Unit:** one (JD requirement, resume) pair. Requirements and resume lines are
  produced by the tool's own parser.
- **Cleaning, done before any labelling or scoring:** the resume was pasted
  from a PDF, so lines wrapped mid-sentence were rejoined (one bullet per line).
  Nine section headings that the parser read as requirements (e.g. "What You'll
  Need", "Data & Reporting") were deleted from the JD files, and one bullet
  split across lines was rejoined. No requirement text was otherwise changed.
  Result: 12 JDs, 186 requirement rows, 32 resume lines.

### Labels

Each pair gets one label, assigned **before** any method's scores are seen:

| Label | Meaning |
|---|---|
| `covered` | A reader would agree the resume shows this, from one or more lines |
| `partial` | Related experience, but weaker or narrower than asked (e.g. asks for Kubernetes, resume shows Docker) |
| `missing` | Nothing in the resume supports it |

`evidence_lines` lists the resume line numbers (from `data/resume_lines.csv`)
that support a `covered` or `partial` label, e.g. `3` or `3; 7`.

Rules decided in advance:

- Judge what the resume *shows*, not what the person probably knows.
- Soft skills ("strong communication") are labelled like everything else.
- Degree or years-of-experience requirements are labelled from the resume text.
- If unsure between two labels, choose the weaker one and write why in `notes`.

**Agreement check:** a second person labels a random 20% of pairs
independently. Cohen's kappa is reported. It is a ceiling on how well any
method can be expected to do.

## Split

By **job description**, never by row, so a posting's requirements cannot appear
on both sides. 40% of JDs for dev, 60% for test, seed 13. `split.json` stores a
SHA-256 of the test JDs and their labels; `python -m experiment.split --verify`
must pass before every evaluation.

All choices are made on dev only: thresholds, the hybrid weight, and which
embedding model is the primary comparison.

## Methods

| ID | Method |
|---|---|
| A | TF-IDF cosine, with synonym rules (**baseline**, the tool's default) |
| B | TF-IDF coverage |
| C | BM25 (same tokenisation as TF-IDF) |
| D | Sentence embeddings: `all-MiniLM-L6-v2`, `bge-small-en-v1.5` |
| E | Hybrid: alpha × embeddings + (1 − alpha) × TF-IDF cosine |
| Ablation | TF-IDF cosine without synonym rules |

For each requirement, a method's *support* is its best score over all resume
lines, and the line with that score is its predicted evidence.

## Metrics

- **Primary:** AUPRC for the gap class (`missing`), with 95% cluster-bootstrap
  intervals over JDs (2,000 resamples). Threshold-free, so methods with
  different score scales are compared fairly.
- **Secondary:** precision, recall and F1 at the dev-chosen threshold; AUPRC
  when `partial` also counts as a gap; evidence accuracy (is the best line one
  of the labelled evidence lines?).
- **Comparison:** paired cluster bootstrap for each method minus the baseline.

## Error analysis

Every test error of the baseline and the primary embedding model is categorised
by hand. Planned categories: synonym, paraphrase, generic word, soft skill,
exact-term needed, label ambiguity, parser problem, other.

## Commitments

- The test split is evaluated once for the pre-registered result. Every test
  run is logged automatically in `results/TEST_RUNS.md`.
- Results are reported whatever they show, including if H1 is not supported.
- Known limitations are stated up front: a small number of JDs and resumes, one
  main labeller, English only.

## Deviations

*(None yet.)*
