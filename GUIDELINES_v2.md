# Labelling guidelines v2 (frozen 2026-12-20)

**Why v2 exists.** With the v1 rule "judge what the resume *shows*", two labellers
agreed on only 35% of rows (Cohen's kappa 0.11; see `results/agreement.md`). Almost
every disagreement was one labeller reading the resume more generously than the
other, on soft skills, broad duties and experience requirements. v2 replaces
judgement calls with rules that two people can apply the same way.

**Goal:** given the same requirement and resume, two labellers following this
document should reach the same label without discussing it.

**Status:** frozen on 2026-12-20 after the calibration round (section 7). The changes it caused are marked *(calibration)* below and listed at the bottom.

---

## 1. Labels

| Label | Meaning |
|---|---|
| `covered` | The resume meets the requirement under the rules below. |
| `partial` | The resume meets part of it, or something close but weaker or narrower (rules below say exactly when). |
| `missing` | The requirement is assessable from a resume, and the resume does not meet it. |
| `n/a` | **New in v2.** The requirement cannot be judged from any resume: location, availability, visa, willingness, personality traits, company-specific eligibility. Excluded from the evaluation. |

`n/a` matters: in v1 rows like "Being based in the UAE" or "a proactive mindset"
were forced into *missing* by one labeller and *covered* by the other. Neither
was wrong; the question simply had no answer in a resume.

## 2. Decision procedure

Work through these in order and stop at the first rule that applies.

1. **Is it assessable from a resume at all?** If not (section 3), label `n/a`.
2. **Split it into parts** (section 4). Label each part, then combine them.
3. **Which kind of requirement is it?** Apply the matching rule in section 5.
4. **Choose the evidence:** the fewest resume lines that together justify the label.
5. **Still unsure?** Choose the weaker label and write the reason in `notes`.

## 3. Not assessable → `n/a`

- **Location, relocation, visa, working hours, office attendance, start date,
  availability.** E.g. "Based in Riyadh", "Full-time availability from 2027",
  "Comfortable with flexible hours".
- **Willingness and attitude.** E.g. "Willingness to learn about airport
  operations", "Eagerness to learn", "Humble, curious, growth mindset".
- **Personality traits with no observable behaviour.** E.g. "proactive",
  "ambitious", "results-driven", "self-motivated", "passion for quality",
  "empathetic".
- **Company-specific eligibility.** E.g. "eligible for the 2027 campus hiring
  program", "graduated in 2025, 2026 or 2027" when it depends on dates the
  resume may not show.
- **Section headings, or lists of interest areas that are not requirements.**
  E.g. Capgemini's "Areas you can apply for". *(calibration)* Short Title-Case
  sub-headings ("AI / Machine Learning", "AI Frameworks & Tools") are now removed
  when v2 rows are prepared (`prepare_labels --drop-headings`), because both
  labellers marked two of them `covered` in calibration. If one still appears,
  label it `n/a`.

- **General thinking skills**: "strong problem-solving", "analytical skills",
  "logical thinking", "attention to detail", "solid debugging and
  troubleshooting *mindset*". Every resume implies these, so a labeller can only
  guess. *(Decided 2026-12-09.)* Exception: a named technical practice
  ("debugging and testing skills", "data analysis using SQL") is not a thinking
  skill. Label it under section 5.1 or 5.2.

## 4. Requirements with several parts

- **"X, Y and Z"** (all required): `covered` if all are covered, `partial` if at
  least one is covered or partial, `missing` if none are.
- **"X, Y or Z" / "at least one of" / "such as" / "e.g."**: the best single part
  decides. "Node.js, Golang, Java, or Python" is `covered` if any one is.
- **"X; Y is a plus"**: label only X. Ignore the nice-to-have part.
- **Whole row marked "nice to have"**: label it exactly like a required row. The
  bar does not drop.

## 5. Rules by kind of requirement

### 5.1 Named technology, tool or language
- **Named in a project or role line** (used for something) → `covered`.
- **Named only in a skills list:**
  - wording is "knowledge of", "familiarity with", "understanding of" → `covered`;
  - wording is "experience with", "hands-on", "proven", "strong", "expert" → `partial`.
- **A different tool doing the same job** (Docker for Kubernetes, MySQL for
  PostgreSQL, Gemini for "OpenAI") → `partial`. Exception: if the requirement says
  "or similar" or "e.g.", it is `covered`.
- **Same broad area, different job** (backend tools for frontend practices) → `missing`.
- *(calibration)* **A technique described without its name counts as named.** If a
  line clearly describes the technique, apply the rules above as if the name were
  there: a retriever whose results an LLM uses to answer *is* RAG. Work that is only
  related (keyword matching for "embeddings") does not count. Write the reasoning in
  `notes`.

### 5.2 Activities and duties ("Build new features for the app", "Document experiments")
- **Ignore the employer's context.** "For The Groves app" or "for our
  customers" does not need to match. Judge the activity itself.
- The resume describes **the same activity** (building features, writing
  documentation, fixing bugs) → `covered`.
- **The same activity in a clearly different setting** that the requirement
  depends on (e.g. mobile release management, but the resume shows only web) →
  `partial`.
- **A domain the requirement names as essential** (payments, ticketing, aviation)
  must appear in the resume for `covered`. Without it → `partial` if the activity
  matches, `missing` if not.

- *(calibration)* **Kinds of data** ("structured and unstructured data",
  "time-series data"): each kind needs its own line showing work with that kind of
  data (PostgreSQL schemas → structured; parsing job-posting or resume text →
  unstructured). Then combine the parts with section 4. Never reason "all data is one
  of these, so any data work counts".

### 5.3 Years of experience
- **Count** roles with dates, **including internships at full length**. Don't
  count projects, coursework or university team roles. Overlapping periods count
  once. *(Decided 2026-12-09.)*
- **Exclusions in the requirement win.** If the requirement says "excluding
  internships", "post-graduation" or "full-time", count only roles that fit.
  The same applies to any other stated condition, e.g. "2 years *in backend
  development*" counts only backend roles.
- **Count up to** the date the dataset was labelled, written once in the data
  README (v2: 2026-12-09).
- **Label:** at least the requirement → `covered`; at least half of it → `partial`;
  less than half → `missing`.

### 5.4 Soft skills with observable behaviour
Use this section only for skills a resume line can *show*. Pure traits are
`n/a` (section 3).

| Skill | `covered` only if a line shows… | otherwise |
|---|---|---|
| Leadership | leading people (e.g. "led a four-member team") | `missing` |
| Teamwork / collaboration | working with named others ("with designers", "in an Agile team", "code reviews") | `missing` |
| Written communication | a publication, documentation, technical writing or a blog | `missing` |
| Verbal communication | presentations, talks, client-facing work | `missing` |
| Stakeholder / client work | contact with clients, users or other teams | `missing` |
| Research skills *(calibration)* | a publication, or a documented study (method and results written up, e.g. a report or blog post) | `missing` |

- When the requirement **combines several of these** ("written and verbal"), use the
  rule in section 4.
- **Never infer a soft skill from technical results alone.** Building a validator
  does not show "communication".

### 5.5 Language ability
- **Covered only if the language is stated** in the resume (a "Languages" line,
  or a study or work location where that language is the official medium of
  study).

- **"Fluency in English"** (or "professional English") → `n/a`. Every applicant's
  resume is in English, so it tells you nothing. *(Decided 2026-12-09.)*

### 5.6 Degrees
- **Degree field** in the list, or "a related field" with an obviously related
  degree (computer science, IT, software, data, maths, engineering) → `covered`.
- **Lower level than asked** (bachelor's for a master's requirement) → `partial`.
- **Grade requirements** ("2:1 or equivalent"): `covered` only if a grade is shown
  that meets it under a standard conversion, otherwise `missing`. If no conversion
  is obvious, use `partial` and write a note.

## 6. Evidence lines
- **List the fewest lines** that justify the label, maximum 3.
- **Prefer a role or project line** over the skills list when both support the
  requirement.
- **`missing` and `n/a` have no evidence lines.**

## 7. Process for the v2 study
1. **Calibration:** both labellers label the same 20 practice rows, taken from
   job descriptions that are *not* in the study, then compare and discuss.
   Unclear rules are fixed here, and v2 is frozen afterwards.
2. **Main labelling:** each labeller works alone. No discussion until both are done.
3. **Agreement:** Cohen's kappa is reported before any adjudication, with and
   without `n/a` rows.
4. **Adjudication:** disagreements are settled by discussion. The adjudicated
   labels become the gold labels, and every change is recorded.
5. **Gold labels and methods:** gold labels are frozen and hashed before any method
   is run, as in v1.

## Changes after calibration

Calibration (2026-12-20): 20 practice rows, Zain and Ihsan, labelled separately.
Agreement 70%, Cohen's kappa 0.54 (weighted 0.61). Six disagreements: three were
clear rules applied wrongly (5.1 "understanding of"; 5.1 + 4 for AWS; 4 "and" for
debugging tools) and needed no change. The other three, plus the two headings both
labellers marked `covered`, led to these changes:

1. **Headings removed at preparation** (section 3). Known limitation: the filter also
   removes short Title-Case requirements such as "Fluency in English", which is
   `n/a` under 5.5 anyway.
2. **Techniques described without their name count** (5.1). From the RAG row.
3. **Kinds of data need a line each** (5.2). From "structured and unstructured data".
4. **Research skills** added to the soft-skill table (5.4). From "written
   communication and research skills".

Decision: no second calibration round. The rules were frozen after this one, so the
four changes above were not re-tested before main labelling. Report this as a
limitation.
