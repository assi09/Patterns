# The app's answers to the doctors' cases (open only after their own answers)

> **Historical record** (2026-11-26), kept as written. For what is true now, see [current.md](current.md).

Every answer below was produced by the app's code; no model was involved in any of them.

> **Since 2026-11-27 the briefing suggests no change itself** (the supervisor starts one), so the
> "Suggested change" column shows what the version of 2026-11-26 did. Today's app would show
> "none" in every row and leave the choice to the supervisor.

| Case | Briefing the supervisor would read | Suggested change |
|---|---|---|
| R1 | *(no items)*. The report's headline: "This week the team's steps fell against the four weeks before; the rest held steady." The drop is below the size the briefing mentions. | none |
| R2 | *(no items)*. Headline: "No clear team-wide change this week against the four weeks before." | none |
| R3 | No report and no briefing: "4 of the 5 people needed had data." | none |
| S1 | "Time asleep has been lower for 3 weeks running: median change −46 min against the four weeks before (8 of 8 people)." Then "In the same week, the team's calendars were busier than usual…" | Evening boundary, Nov 24 to Dec 7, measured on time asleep, waiting for approval. |
| S2 | "Time asleep fell this week: median change −49 min against the four weeks before (8 of 8 people)." Then "In the same week, the team's calendars were busier than usual…" | none: a one-week change is "new", not lasting. |

**Known issue for the discussion, fixed since in #256:** these briefing lines said "against the
four weeks before", but that figure uses a fixed baseline: the 28 days before the first of the
last four weeks. So S2's report says −56 min, and its briefing −49 min, for the same week. After
#256 the briefing names its own dates instead ("against Sep 22 to Oct 19"). The two figures still
differ, because they answer different questions. Is showing both, each with its own dates, clear
to a supervisor?
