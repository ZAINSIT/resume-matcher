# Resume ↔ Job Description Matcher

Compares a resume against a job description and reports, requirement by
requirement, **what your resume already supports** and **where the gaps are**.
Built to replace the manual, error-prone process of tailoring a resume to
every posting by eye.

## Quick start

```bash
pip install -r requirements.txt
python cli.py --resume tests/sample_data/sample_resume.txt --jd tests/sample_data/sample_jd.txt
python cli.py --resume my_resume.txt --jd some_job.txt --threshold 0.12 --output report.md
python -m pytest
```

## How it works

1. **Parse** – the resume is split into bullet lines. The job description is
   parsed *section-aware*: only lines under headers like "Responsibilities" or
   "Requirements" count as requirements (intro text, benefits and "About us"
   are ignored). Falls back to plain line splitting if no headers exist.
2. **Normalize** – common equivalent phrasings are mapped to one token
   ("large language model" / "LLMs" → `llm`, "REST APIs" / "RESTful" →
   `restapi`, ...). Display text is never altered.
3. **Vectorize** – TF-IDF with unigrams and bigrams, fit on resume + JD
   together so both share one vocabulary.
4. **Score** – cosine similarity between every JD requirement and every resume
   line; each requirement keeps its best-matching resume line.
5. **Report** – requirements scoring below the threshold are gaps. Requirements
   with zero shared vocabulary report "no related terms found" rather than a
   misleading closest line.

## Design decisions

- **TF-IDF baseline before neural embeddings.** Needs no model download or API
  key, runs instantly, and gives a baseline that a future embedding model has
  to beat. Resume/JD matching leans heavily on shared skill vocabulary, which
  TF-IDF handles reasonably.
- **Coverage as the headline metric.** Average cosine similarity is naturally
  low for short lines (typically 5-15%), so "share of requirements covered" is
  easier to interpret than the raw average. Both are shown.
- **Swappable vectorizer.** `TextVectorizer` is a small `fit` / `transform`
  interface, so an embedding backend can replace it without touching the
  matcher or report code.

## Known limitations (please read)

- **No true semantic understanding.** TF-IDF cannot tell that "built
  microservices" supports "distributed systems experience" unless the words
  overlap. The hand-written synonym list reduces this but only covers the
  terms in it.
- **Thresholds are not calibrated.** Two scoring modes exist (`--scoring cosine`
  or `coverage`), each with a starting-point threshold (0.10 / 0.30) that has not
  been validated on labeled data. Neither mode is proven better yet.
- **No stemming.** "integrate" vs "integration" do not match.
- **Soft-skill requirements score poorly** ("strong communication skills"),
  because resumes rarely use the same words.
- **Plain-text input only.** No PDF/DOCX parsing yet.
- **Single process, in memory.** Fine for one resume against a handful of JDs;
  not yet a multi-user service.

## Evaluation log

First real-world run (one real JD, 18 requirements, cosine scoring) exposed:

| Failure | Cause | Fix |
|---|---|---|
| "Advanced Python expertise including:" scored as a requirement | list-intro lines not skipped | skip lines ending in ":" |
| "NoSQL: MongoDB, DynamoDB" matched an SQL line | synonym rules had no word boundaries, rewriting "NoSQL" to "no sql" | `\b` boundaries; NoSQL rule before SQL rule |
| "best engineering practices" matched "Bachelor of Engineering" | generic word carried weight | generic-word stoplist |
| "NLP" did not match "natural language processing" | missing synonym | added |
| Long requirements scored low vs good lines | cosine penalizes length mismatch | added `coverage` scoring mode (unvalidated) |

Regression tests for each failure are in `tests/test_matcher.py`.

## Experiment: TF-IDF vs. embeddings

A pre-registered evaluation of whether sentence embeddings detect gaps better
than this TF-IDF baseline. Design, hypotheses and labelling rules:
[`EXPERIMENT.md`](EXPERIMENT.md).

**Result:** they did not. On 133 hand-labelled test requirements, MiniLM scored
0.813 gap AUPRC against 0.835 for TF-IDF (Δ −0.022, 95% CI [−0.104, +0.040]).
TF-IDF misses paraphrases and is too strict; embeddings accept merely related
lines and are too generous; a 70/30 mix ties the baseline. A blind second
labeller agreed with my labels only 35% of the time (kappa 0.11), so how strictly
"covered" is defined matters more than the choice of method. Details, error
analysis and a label-noise check are in [`EXPERIMENT.md`](EXPERIMENT.md#results-2026-12-09).

```bash
pip install -r requirements.txt -r requirements-experiment.txt
# 1. put job descriptions in data/jds/*.txt and resumes in data/resumes/*.txt
python -m experiment.prepare_labels      # creates data/labels.csv to fill in
# 2. label every row (covered / partial / missing + evidence line numbers)
python -m experiment.split               # makes and hashes the dev/test split
# 3. commit data/split.json + EXPERIMENT.md, then:
python -m experiment.run_eval --eval dev
python -m experiment.run_eval --eval test   # the one-shot, logged run
python -m experiment.error_analysis export  # categorise errors by hand, then: import
python -m experiment.sensitivity            # exploratory label-noise check
```

Resumes, resume lines and error files with resume text are git-ignored.

### v2 (in progress): two human labellers

The next study uses the stricter rules in [GUIDELINES_v2.md](GUIDELINES_v2.md),
including a fourth label, `n/a`, for requirements no resume can show (location,
headings, personality). `n/a` rows are left out of the evaluation. Before the
main labelling, both labellers practise on 20 rows from job descriptions that
are not in any study:

```bash
python -m experiment.calibration prepare   # data/calibration: labels_zain.xlsx, labels_colleague.xlsx
# each labeller fills their own workbook, alone
python -m experiment.calibration compare   # agreement with and without n/a + every disagreement
```

## Roadmap

1. **Evaluation set** – hand-label 10-20 real resume/JD requirement pairs as
   "covered" / "not covered", then measure precision and recall of the gap
   detector and pick the threshold from data instead of by eye.
2. **Neural embeddings** – replace TF-IDF with a sentence-embedding model and
   compare against the baseline on the evaluation set. Report whether it
   actually helps and by how much.
3. **Service layer** – FastAPI endpoint: upload a resume once, match against
   many JDs.
4. **Scaling** – cache resume embeddings so they aren't recomputed per request,
   store them in a vector database (Chroma / FAISS), and batch JD processing.
5. **LLM-written suggestions** (optional) – turn gaps into concrete rewrite
   suggestions, keeping suggestions grounded in what the resume actually says.

## Project structure

```
resume_matcher/
  parser.py      section-aware chunking of resume and JD text
  vectorizer.py  synonym normalization + TF-IDF vectorizer wrapper
  matcher.py     requirement-to-resume-line scoring, coverage and gaps
  report.py      readable report output
cli.py           command-line entry point
tests/           unit tests and sample data
```
