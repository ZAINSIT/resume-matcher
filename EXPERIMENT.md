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

## Results (2026-12-09)

Single pre-registered test run: 7 JDs, 133 requirements, 57% gaps (so a random
ranking scores about 0.57 AUPRC). Full tables: [`results/results_test.md`](results/results_test.md).

| Hypothesis | Result |
|---|---|
| **H1** best embedding (MiniLM, chosen on dev) beats TF-IDF cosine | **Not supported.** 0.813 vs 0.835; Δ −0.022, 95% CI [−0.104, +0.040] |
| H2 hybrid at least as good as the best single method | Consistent: hybrid 0.840 vs best single 0.836, a tie in practice (Δ vs baseline +0.005, CI [−0.031, +0.028]) |
| H3 synonym rules help TF-IDF | Not supported: +0.001 without them, CI [−0.012, +0.028] |
| H4 coverage scoring not better than cosine | Supported: Δ −0.028, CI [−0.063, +0.012] |

BGE-small was the one reliably worse method (Δ −0.086, CI [−0.170, −0.026]),
on dev and on test.

**How the two methods fail** ([`results/error_analysis_test.md`](results/error_analysis_test.md)).
Both made 36 errors at their dev-chosen thresholds, but different ones (only 11
requirements shared):

- TF-IDF is **too strict**: 34 of its 36 errors are false gaps. The main causes
  were paraphrase (8), the key term being present but not picked up (7), and
  generic words driving the match (6). In 10 more, TF-IDF found the correct
  evidence line but scored it under the threshold.
- MiniLM is **too generous**: 26 of its 36 errors are missed gaps. 9 accepted a
  merely related line as proof (e.g. a backend tool list for "frontend
  engineering practices").
- No error was due to synonyms, consistent with H3: the rules cover what they
  were written for, and nothing beyond.
- The secondary evidence accuracy favours the hybrid (63% vs 53% for TF-IDF):
  it more often points at the right resume line, even though it does not
  separate gaps from covered requirements better.

**Label noise** (exploratory, [`results/sensitivity_test.md`](results/sensitivity_test.md)).
On a second look during error analysis, I judged 14 of my own test labels
debatable; 11 of them were MiniLM "missed gaps", where the resume arguably did
show the skill. Removing those 14 rows moves MiniLM from −0.022 to +0.005
against TF-IDF, and the hybrid to +0.028 (CI [−0.021, +0.080]). This check is
biased (only error rows were re-examined), so it does not overturn H1, but it
shows the gap between the methods is smaller than one labeller's mistakes.

**Labeller agreement** ([`results/agreement.md`](results/agreement.md); see
deviation 2). On a random 37 rows, a blind LLM second labeller agreed with me
on only 35% of labels (Cohen's kappa 0.11; 0.15 for gap vs not gap), which is
poor. The disagreement is not random: in 22 of the 24 disagreements the second
labeller was more generous, mostly on
- soft skills and traits ("strong logical thinking", "proactive", "results-driven"),
  which I labelled *missing* unless stated outright and it labelled *covered*
  when projects demonstrate them; and
- broad duties ("build new features for the app", "support website
  development"), which it matched to general project experience.

So the rule "judge what the resume *shows*" was not specific enough: whether
results *show* a trait is exactly where two careful readers split. This is the
same direction as MiniLM's errors and as most of my *label ambiguity* flags,
which suggests part of MiniLM's "too generous" errors are a labelling-strictness
question rather than a model failure. A second labeller that is an LLM may share
the embeddings' way of judging meaning, so this does not settle who is right.

**Conclusion.** On this data, sentence embeddings did not find resume gaps
better than TF-IDF. The two fail in opposite directions, and a 70/30
TF-IDF/MiniLM mix is the best trade-off. But the differences between methods
(about 0.02 AUPRC) are far smaller than the disagreement between labellers, so
the main limit on any conclusion is the task definition itself: how strictly
"the resume shows it" should be read, especially for soft skills and broad
duties. A follow-up should write that rule down precisely, use two human
labellers, and only then compare methods again.

## Commitments

- The test split is evaluated once for the pre-registered result. Every test
  run is logged automatically in `results/TEST_RUNS.md`.
- Results are reported whatever they show, including if H1 is not supported.
- Known limitations are stated up front: a small number of JDs and resumes, one
  main labeller, English only.

## Deviations

1. **Error categories, both directions (2026-12-09, after the test run).** The
   pre-registration named the categories but not how they apply to each error
   type. As applied during the hand analysis:
   - *exact-term needed*: the requirement hinges on one key term or fact. For a
     missed gap, a merely related line was accepted (Docker for Kubernetes); for a
     false gap, the resume contains the key term but the method did not pick it up.
   - *generic word*: the method matched on low-value general words instead of
     what the requirement is about. For a missed gap, they made an unrelated line
     look like proof; for a false gap, they drove the match so the real proof was
     overlooked.
   - One note was used consistently within *other*: "right line, score below
     threshold" (the method's best line was one of the labelled evidence lines,
     but its score fell under the dev-chosen threshold).
   Labels and categories were not changed by this; only the definitions are written
   down.
2. **Second labeller is an LLM, not a person (2026-12-09, after the test run).**
   The plan said a second *person* would label a random 20%. No second person
   was available, so the 37 sampled rows (seed 13) were labelled by a fresh
   Claude agent that was given only the requirement text, the resume lines and
   the labelling rules above, in a separate folder, and never saw the first
   labels or any method's scores. The assistant that helped run the study had
   already seen labels and errors, so it did not label. An LLM is not a neutral
   human second opinion: it may itself judge meaning the way embeddings do, so
   this kappa says how reproducible the labels are under the written rules, not
   how much two people agree.
