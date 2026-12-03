# Frozen audit questions: is TAWOS usable for a weekly ticket-load label? (2026-12-02)

**A data audit only.** It changes no product code, calls no model and makes no go/no-go decision;
the owner decides after reading the numbers. This file is committed before `eval/tawos_audit.py`
is written or run, and its questions and definitions do not change after the numbers are seen. A
question asked later goes in a separately labelled second section of the results.

## The data

- **TAWOS v1.1** (Tawosi, Al-Subaihin, Moussa, Sarro; MSR 2022), DOI 10.5522/04/21308124: a MySQL
  8.0.22 dump of Jira issues from open-source software projects. Apache 2.0, research use only.
- **No attempt is made to re-identify a contributor.** User ids are database keys with no link to
  the source Jira; we do not look them up, join them to anything outside the dump, or read ticket
  text by hand for this audit.
- The dump and every raw row stay outside git (`data/` is ignored) and in a throwaway local MySQL
  container that is removed after the run.
- **Recorded:** the download URL, file size, the repository's MD5 and our own SHA-256, the date,
  the time the download took, and the MySQL version the dump was loaded into.

## Definitions, fixed now

- **Resolved ticket:** `Resolution_Date IS NOT NULL`. The `Resolution` value is not used to filter
  (it is reported, see Q2), because which resolutions count as work is not decided.
- **Assigned:** `Assignee_ID IS NOT NULL`.
- **Pointed:** `Story_Point IS NOT NULL`. A value of 0 is reported separately (`Story_Point > 0`),
  since 0 may mean "not estimated".
- **Week:** the ISO week of `Resolution_Date` (stored in UTC), Monday to Sunday, keyed by its
  Monday.
- **Person:** one `Assignee_ID`. User ids are per project (`User` holds only `ID` and
  `Project_ID`), so one human who works in two projects is two persons here. See Q7.
- **Active week:** a week in which the person has at least one resolved, assigned ticket. A
  **person-week** is one active week of one person.
- **Text present:** `Title` or `Description_Text` is not NULL and has at least one non-space
  character.
- **Token estimate:** characters ÷ 4, a common rule of thumb for English text. It is an estimate,
  not any model's tokenizer.
- **Distributions** are reported as min, 10th, 25th, 50th, 75th and 90th percentiles, max and
  mean.

## The questions

**Q1. Coverage of the fields the label needs**
- Count all issues, and issues with each of the following:
  - a story point (non-null, and > 0);
  - an assignee;
  - a resolution date;
  - all three of these (non-null point).
- Report the same five counts for each project, by public project key.
- Report the range of resolution years and the number of resolved tickets per year.

**Q2. What "resolved" covers**
- Among resolved tickets, report the counts by `Resolution` value, including NULL, and by
  `Status` value.

**Q3. Weeks per person**
Do this twice:
- (i) over resolved, assigned tickets;
- (ii) over resolved, assigned and pointed tickets.

For each, report:
- the number of persons, and of person-weeks;
- the distribution of active weeks per person;
- how many persons have at least 4, 8, 12 and 20 active weeks, and how many person-weeks those
  persons hold;
- the distribution of tickets per person-week;
- for (ii), the distribution of story points per person-week.

**Q4. Gaps**
Count these for persons with at least 8 active weeks, under Q3 (i) and Q3 (ii):
- **Span:** the weeks from the person's first active week to their last, inclusive.
- **Gap week:** a week in the span with no resolved ticket.

Report:
- total span weeks and total gap weeks;
- the distribution of each person's gap share (gap weeks ÷ span weeks);
- the distribution of each person's longest run of gap weeks.

These counts cannot tell no work from no record, and they are reported as gaps without a reason.

**Q5. Ticket text**
These counts cover two groups:
- (a) all resolved, assigned tickets;
- (b) the resolved, assigned tickets of persons with at least 8 active weeks under Q3 (i).

For each group, report:
- tickets with a title, with description text, and with both;
- length distributions in characters for titles and for description text, counting only tickets
  where each is present;
- the total token estimate in three versions:
  - titles only;
  - titles plus full description text;
  - titles plus description text cut at its first 1,000 characters. **The cut at 1,000 is an
    illustration for the cost estimate, not a decision.**

**Q6. Effort fields**
For all issues, and for resolved assigned tickets, count those with each field below non-null and
> 0:
- `Timespent`;
- `Total_Effort_Minutes`;
- `In_Progress_Minutes`;
- `Resolution_Time_Minutes`.

**Q7. Per-project user ids**
- Report the rows in `User`, the distinct assignee ids on issues, and the distinct assignee ids per
  project.
- Report the count of issues whose assignee's `User.Project_ID` differs from the issue's
  `Project_ID`. This checks the assumption that each id belongs to one project.
- **What this does to person counts:** each count in Q3 is a count of per-project ids, an upper
  bound on distinct humans. Someone active in two projects appears as two persons with fewer weeks
  each. Merging ids across projects would need the re-identification the terms forbid, so the
  audit does not try.

## Output and privacy

- `eval/results/tawos_audit_2026-12-02.json` holds counts, shares and distribution percentiles
  only: no user id, no issue id or key, no text and no per-person rows. Project keys appear because
  they are the public names of open-source projects.
- `eval/results/tawos_audit_2026-12-02.md` is a short reading of the same numbers.
- The results record this file's commit hash, the script's commit and the command.

Command, from the repository root, with the throwaway container running:
`python eval/tawos_audit.py`.
