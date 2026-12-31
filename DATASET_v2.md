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

### Amendment 1 (2026-12-31, after the first search run, before any re-search)

The first run (Indeed, 2026-12-31) followed the rules above exactly, and four slots
got a posting for a different job: be1 a Software Tester, ds1 an Annotation
Analyst, ds2 a Data Analyst (for the data-scientist slot), fs4 an Application
Developer. The rules had no title check. Two rules are added and applied to
**all 10 slots the same way**, not only to the four that looked wrong:

1. **Title check.** The job title must contain the role term of its slot:
   fs = "full stack" / "full-stack" / "fullstack"; be = "backend" / "back-end" /
   "back end"; ai = "AI" or "machine learning" / "ML"; ds1 = "data analyst";
   ds2 = "data scientist". Extra words in the title are allowed
   ("Java Full Stack Developer", "Junior Data Analyst - Finance").
2. **Level check when no years are stated.** "Intern", "fresher", "graduate" or
   "trainee" in the title or text counts as 0-1 yr. "Junior" counts as 0-2 yrs.
   "Senior" counts as 4+ yrs. A posting with no years and none of these words
   fails the level check. (This is how the first run had already been done.)

Result of applying them to the first run:

| slot | first-run posting | title check | outcome |
|------|-------------------|-------------|---------|
| fs1 | Senior Full Stack Engineer (Abu Dhabi, 6+ yrs) | pass | kept |
| fs2 | Java Full Stack Developer (Bengaluru, 2-3 yrs) | pass | kept |
| fs3 | Full Stack Flutter Developer Fresher (Vapi, 0-1 yr) | pass | kept |
| fs4 | Application Developer (Abu Dhabi) | fail | re-search |
| be1 | Software Tester (Abu Dhabi) | fail | re-search |
| be2 | Backend Developer Intern (Vapi) | pass | kept |
| ai1 | AI Engineer Fresher (Gurugram) | pass | kept |
| ai2 | AI Engineering Intern (Dubai) | pass | kept |
| ds1 | Annotation Analyst (Gandhinagar) | fail | re-search |
| ds2 | Junior Data Analyst - Finance (Abu Dhabi) | fail | re-search |

Re-search: same board, region, query and sort, run again from the top of the
results, taking the first posting that passes every rule including these two.
Rejected first-run URLs are kept in data/v2/jd_sources_rejected.csv.

**Fallback (fixed now, before re-searching):** if a slot has no eligible
posting in the first 50 results, run the query again without its level word
("junior", "fresher", "senior", "intern") and keep the level check. If that also
finds nothing in 50 results, the slot moves to the other region with the same query,
and the swap is reported.

### Amendment 2 (2026-12-31, during the re-search, before fs4/be1/be2 are filled)

Written down because the re-search needed these judgments. They are applied to
every slot, including those already filled (all filled slots already meet them).

1. **Level means the posting's whole stated range sits inside the slot's range.**
   "Freshers or 1-2 years" fits 0-2. "Freshers to 5 years", "1-3 years" and
   "2+ years" do not fit 0-2. "8+ years" fits 4+.
2. **50 results means the first 50 listed in date order**, counting every
   result, even ones skipped on title alone. A repeated page does not count
   twice.
3. **Requirement text must be copied word for word** from the posting.
   Paraphrased or summarised lists are not used.
4. **Eligibility lines (nationality, visa, location) do not disqualify a
   posting.** They stay in the text and are labelled under GUIDELINES_v2 like
   any other requirement. (This affects ds2, a programme for UAE nationals.)
5. be2's first-run posting is titled **PHP Laravel Intern** (first reported
   as Backend Developer Intern) and fails the title check, so be2 is searched
   again.

### Amendment 3 (2026-12-31, before any v2 row is labelled): trimming postings

The section-aware parser misses headings it does not know ("The work",
"What you bring") and keeps pay, benefits and application questions when it
finds none. v1 postings were trimmed to their requirement sections before
labelling, so v2 postings are trimmed the same way, by this rule:

1. The full description is extracted from the saved Indeed page (HTML only)
   into `data/v2/jds_full/<id>.txt`, word for word. The page itself is kept
   locally in `data/v2/raw_html/` (git-ignored).
2. `data/v2/jds/<id>.txt` keeps only the lines under headings that name
   **duties or requirements**: responsibilities, the work, requirements,
   qualifications, skills (required, essential, technical, preferred, nice to
   have, a plus), "what you bring/have", "what we are looking for",
   communication or candidate requirements, the stack. It drops the title and
   metadata lines, intro and "about" text, pay, benefits, "what you get",
   engagement details, how to apply and application questions. Indeed's own
   structured fields at the end of a page ("Education:", "Location:", "Ability
   to commute/relocate:") count as metadata and are dropped. "About the role"
   is dropped even when it contains a list (ds2).
3. Kept lines are copied word for word. The headings themselves are removed,
   so every remaining line of 3 or more words becomes one row (the same
   3-word minimum as v1; shorter stack items such as "Node" are dropped).
4. Eligibility lines (nationality, visa, location) are labelled only if they
   sit inside a kept section (this refines Amendment 2, point 4).

Result: rows per posting are fs1 25, fs2 24, fs3 33, fs4 11, be1 28, be2 11,
ai1 11, ai2 13, ds1 10, ds2 37. Over the 27 pairs that is **540 rows**, more
than the ~400 planned. All are kept: no cap is applied, because a cap chosen
after seeing the postings would be a new choice made with the data in view.
Region split ended 7 India / 3 UAE (fs4 and be1 fell back to India).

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
