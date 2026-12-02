# TAWOS audit, 2026-12-02: the numbers

Answers to `eval/tawos_audit_questions_2026-12-02.md`, which was committed (`1e91ab0`) before any
query ran. The script commit is `3d92dca`. Every number is in `tawos_audit_2026-12-02.json`. They
are counts only: no user id, no issue id, no ticket text. No go/no-go is given here; that is the
owner's call.

## Download and load

- **Source:** `https://ndownloader.figshare.com/files/37806375` (DOI 10.5522/04/21308124), TAWOS
  v1.1.
- **File:** `TAWOS.sql.zip`, 637,550,449 bytes. The MD5 `e9c5ecc7…94` matches the published one.
  SHA-256 `278984f7…17f7`. It unzips to a single 4,313,856,480-byte `TAWOS.sql`.
- **Downloaded** 2026-12-02 20:23:55–20:37:01 UTC, which took 785 s.
- **Loaded** into a throwaway MySQL **8.0.46** container in 1 min 43 s, with no errors.
  - 8.0.22 has no arm64 image.
  - The dump header says it was taken from server 8.0.21, while the README says 8.0.22.
- **Loaded counts:** 458,232 issues, as the README states, in 39 projects.

## Answers

**Q1. Coverage**

| | Issues |
|---|---|
| All | 458,232 |
| With a story point (> 0) | 65,427 (63,011) |
| With an assignee | 261,831 |
| With a resolution date | 352,632 |
| With all three | **54,200** |

- Resolved tickets run from 2004 to 2020.
- One project, DM, holds 18,041 of the 54,200 tickets with all three, which is 33%. The next
  largest are EVG (5,112), TIMOB (4,223), MULE (3,857) and TISTUD (3,225). The full table by
  project is in the JSON.

**Q2. What "resolved" covers.** There are 352,632 resolved tickets.

| Resolution | Tickets |
|---|---|
| Fixed | 153,522 |
| Done | 43,107 |
| Won't Fix | 34,598 |
| Duplicate | 30,608 |
| Won't Do | 12,638 |
| Timed out | 10,731 |
| Cannot Reproduce | 9,460 |

- The remaining 47 values each have 7,025 or fewer tickets.
- By status, 306,222 are Closed.

**Q3. Weeks per person**

| | (i) resolved and assigned | (ii) also pointed |
|---|---|---|
| Persons | 5,201 | 1,372 |
| Person-weeks | 86,269 | 24,013 |
| Active weeks per person: median (p75, p90) | 3 (11, 46) | 4 (18, 52) |
| Persons with at least 4 / 8 / 12 / 20 weeks | 2,313 / 1,594 / 1,270 / 941 | 748 / **532** / 422 / 316 |
| Person-weeks those persons hold, at 4 / 8 / 12 / 20 | 81,966 / 78,200 / 75,207 / 70,310 | 23,083 / **21,967** / 20,936 / 19,298 |
| Tickets per person-week: median (p90, max) | 1 (5, 1,444) | 1 (4, 101) |
| Points per person-week: median (p90, max) | | 5 (23, 26,710,115) |

The maximum of 26.7 million points in one person-week, and the mean of 1,124 it pulls up, are as
the data has them.

**Q4. Gaps, for persons with at least 8 active weeks**

| | (i) | (ii) |
|---|---|---|
| Persons | 1,594 | 532 |
| Span weeks / gap weeks | 315,277 / 237,077 (75.2% gaps) | 78,738 / 56,771 (72.1% gaps) |
| Gap share per person: median (p25, p75) | 0.78 (0.57, 0.89) | 0.75 (0.55, 0.85) |
| Longest gap run in weeks: median (p25, p75) | 31 (12, 66) | 21 (9.75, 46) |

**Q5. Text**

| | (a) all resolved, assigned | (b) persons with at least 8 weeks |
|---|---|---|
| Tickets / with title / with description text | 232,311 / 232,311 / 212,170 | 220,872 / 220,872 / 201,513 |
| Title characters: median (p90) | 56 (90) | 56 (90) |
| Description characters: median (p90, max) | 335 (1,055; 1,391,310) | 331 (1,043; 1,391,310) |
| Tokens, titles only | 3.46 M | 3.29 M |
| Tokens, titles and full description | 35.5 M | 33.6 M |
| Tokens, titles and description cut at 1,000 characters (illustration) | 25.7 M | 24.2 M |

Tokens are estimated as characters ÷ 4, not counted with any model's tokenizer.

**Q6. Effort fields above 0**

| Field | All issues | Resolved and assigned (232,311) |
|---|---|---|
| Timespent | 10,226 | 7,322 |
| Total_Effort_Minutes | 151,254 | 126,154 |
| In_Progress_Minutes | 88,070 | 77,901 |
| Resolution_Time_Minutes | 347,049 | 227,359 |

**Q7. Per-project user ids**

- `User` has 206,162 rows, and 5,808 distinct ids appear as an assignee.
- **0** issues have an assignee from another project, and 0 have an assignee with no `User` row.
  Every id belongs to one project, as assumed.
- Every person count above is therefore a count of per-project ids, an upper bound on distinct
  humans. Nothing was done to merge ids.
