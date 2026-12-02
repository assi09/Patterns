# TAWOS audit, second labelled section: what remains after the proposed filters (2026-12-02)

**A separately labelled follow-up to `tawos_audit_questions_2026-12-02.md`, asked after its
numbers were seen.** These are counts only: no model, no labels and no story-point percentiles
per person. The filters below are proposals sent to the owner, not decisions. This file is
committed before `eval/tawos_audit_filters.py` is written or run, and it does not change after.

## Filters, fixed for this count

- **Ticket kept** if it is resolved (`Resolution_Date` set), assigned, its `Resolution` is in the
  work set, and its story point is in the range.
- **Work set**, two versions:
  - **S (strict):** Fixed, Done.
  - **W (wider):** S plus Complete, Completed, Implemented, Deployed and Resolved.
- **Story point range:** 1 to 100 inclusive, the range in the TAWOS README's own sample query.
  Tickets outside it are dropped, not clipped. The audit reports how many pointed tickets that
  drops.
- **Week:** the ISO calendar week of `Resolution_Date` (UTC), from Monday. Empty weeks exist; they
  are counted, never skipped.
- **Evaluable person-week:** a week in which the person has at least **T** kept tickets **and** at
  least one kept ticket in each of **at least 4 of the 8** calendar weeks before it. T = 2 is the
  proposal; T = 1 is reported beside it, to show what the two-ticket rule removes.
- **Person kept:** at least 8 evaluable weeks. People with at least 1 evaluable week are also
  reported.

## What is reported, for each of S and W, at T = 1 and T = 2

- kept tickets;
- persons with at least 1 evaluable week, and persons kept (at least 8);
- evaluable person-weeks of kept persons;
- the number of projects with a kept person, and the largest project's share of the person-weeks,
  by public project key;
- among kept persons' evaluable weeks, the median (p25, p75) of tickets and of points per week;
- at T = 1, the share of evaluable weeks that have exactly one kept ticket, which is what T = 2
  removes;
- for S at T = 2 and W at T = 2, kept persons and their person-weeks per project, to show which
  project could be held out whole.

**Reference size:** the owner's adviser suggested roughly 100 persons and 3,000 person-weeks as a
minimum. Each version is reported against it. This is a reference, not a pass mark set here.

Results: `eval/results/tawos_audit_filters_2026-12-02.json`.
The command is `python eval/tawos_audit_filters.py`, run from the repository root with the
throwaway container running.
