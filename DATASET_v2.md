# v2 dataset plan (written 2026-12-22, before any v2 posting was collected)

## Goal

About 400 labelled rows (requirement x resume), labelled separately by two people
(Zain and Ihsan) under GUIDELINES_v2.md, then settled where they disagree.

## Why resumes are paired with chosen postings

v1 matched every posting with every resume. With 9 resumes that becomes
9 x 10 postings x ~15 requirements = ~1,350 rows, too many for two volunteer
labellers. People also don't apply to every job. They apply to jobs that roughly fit
them, plus a few that are a stretch. So each resume gets **3 postings: 2 that fit
and 1 stretch** (a neighbouring field). That gives 27 pairs x ~15 requirements = ~400 rows.

The stretch posting also matters for the labels: without it almost every row
would be "covered", and the methods could not be tested on finding real gaps.

## Resumes (data/v2/resumes, git-ignored, used with consent)

| id  | profile                                  | group |
|-----|------------------------------------------|-------|
| r00 | Zain (AI / full-stack, ~1 yr)            | AI    |
| r01 | full-stack, ~5 yrs (React, Node, Go)     | FS    |
| r02 | full-stack, 4+ yrs (React, Node, Azure)  | FS    |
| r03 | full-stack, ~1 yr (Java, MERN)           | FS    |
| r04 | backend, ~4 yrs (Java/Spring, Go)        | BE    |
| r05 | student, backend/infra intern (Go, AWS)  | BE    |
| r06 | fresher full-stack (Vue/React, Node)     | FS    |
| r07 | fresher, conversational-AI intern        | AI    |
| r08 | data-science student (Python, SQL, ML)   | DS    |

## Postings to collect (10, all new)

| id      | group | level           |
|---------|-------|-----------------|
| fs1     | FS    | senior (4+ yrs) |
| fs2     | FS    | mid (2-4 yrs)   |
| fs3     | FS    | junior/fresher  |
| fs4     | FS    | junior/fresher  |
| be1     | BE    | mid             |
| be2     | BE    | graduate/intern |
| ai1     | AI    | junior          |
| ai2     | AI    | junior          |
| ds1     | DS    | junior analyst  |
| ds2     | DS    | junior DS       |

Rules (fixed now so the choice of postings cannot be steered by the resumes):
- Half from India, half from the UAE/Gulf (5 + 5, at least 1 of each per group).
- For each slot: search the job board with the fixed query for its group and
  level, and take the **first** English posting with at least 8 requirement lines.
  Skip a posting only if it fails that rule, and write down why.
- None of the 12 v1 postings or 3 calibration postings may be used.
- Save the text to data/v2/jds/<id>.txt and record the board, query, URL and date
  in data/v2/jd_sources.csv.

### Fixed searches (added 2026-12-31, before any search was run)

Board: Indeed, `in.indeed.com` (India) and `ae.indeed.com` (UAE), in a private
window, logged out, sorted by date. Personalised boards (LinkedIn, Naukri) are not
used, because they rank postings by the searcher's own profile. All 10 searches
are run on the same day.

| slot | region | query                        | level check (skip if it fails) |
|------|--------|------------------------------|--------------------------------|
| fs1  | UAE    | senior full stack developer  | asks for 4+ yrs                |
| fs2  | India  | full stack developer         | asks for 2-4 yrs               |
| fs3  | India  | fresher full stack developer | asks for 0-1 yr                |
| fs4  | UAE    | junior full stack developer  | asks for 0-2 yrs               |
| be1  | UAE    | backend developer            | asks for 2-4 yrs               |
| be2  | India  | backend developer intern     | intern or graduate role        |
| ai1  | India  | AI engineer fresher          | asks for 0-2 yrs               |
| ai2  | UAE    | junior AI engineer           | asks for 0-2 yrs               |
| ds1  | India  | junior data analyst          | asks for 0-2 yrs               |
| ds2  | UAE    | junior data scientist        | asks for 0-2 yrs               |

Region is the location field on the board ("India", "United Arab Emirates").
Take results in the order shown. A posting is eligible only if it is in English,
has at least 8 requirement lines, passes the level check, is not a duplicate of
a posting already taken, and is not a v1 or calibration posting. Every skipped
posting is counted in `skipped_before_this` with its reason. Once a search has
been run, its query is not changed.

## Pairs (data/v2/pairs.csv)

| resume | fit 1 | fit 2 | stretch |
|--------|-------|-------|---------|
| r00    | ai1   | ai2   | fs3     |
| r01    | fs1   | fs2   | be1     |
| r02    | fs1   | fs2   | ds1     |
| r03    | fs3   | fs4   | ai1     |
| r04    | be1   | be2   | fs1     |
| r05    | be1   | be2   | ai1     |
| r06    | fs3   | fs4   | ai2     |
| r07    | ai1   | ai2   | ds2     |
| r08    | ds1   | ds2   | ai2     |

27 pairs. Each posting is used 2-4 times, so the results are bootstrapped by
posting, not by row (rows from the same posting are not independent).

## Steps

1. Collect the 10 postings (rules above).
2. `python -m experiment.prepare_labels --data data/v2 --drop-headings`
   (only the pairs in pairs.csv are written).
3. Zain and Ihsan each label a separate copy without seeing the other's labels or any model score.
4. Agreement (kappa), then a discussion to settle disagreements into the final labels.
5. Fix the plan in advance (dev/test split, metrics, LLM-judge baseline) and tag the commit before any method is run.

## Known limitation

Zain labels his own resume (r00). Ihsan's separate labels are the check on that;
the results will also be reported without r00.
