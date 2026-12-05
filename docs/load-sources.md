# What lined up with the team's load: its own activity or its work

Added 2026-12-05. Code: `backend/app/teams/load_sources.py` (code's decision and sentence) and
`backend/app/teams/investigation.py` (the investigation agent's `load_sources` tool, and how its
findings and summary are held to code's answer). Tests: `backend/tests/test_load_sources.py`
(several many-seed tests listed in `slow_tests.txt`) and `backend/tests/test_investigation.py`.
Evaluation: `eval/investigation_golden.py` (load cases) and `eval/load_sources_real.py`.

## The problem

A rise in strain or resting heart rate, or a drop in HRV, recovery or time asleep, can come from a
hard training week (a team 10K, a cycling challenge, people getting back into running) as easily
as from work. The weekly report shows the move, and the calendar line shows whether meetings rose.
But nothing told a supervisor when the team's **own activity** rose the same week. So training
could be read as overwork, and an overwork week could be put down to training.

## What it does

For the report's week, code decides what lined up with any clear move in the team's load and
recovery figures (strain, physical stress signs, HRV, resting heart rate, recovery, time asleep):

| Code's answer | When |
|---|---|
| `activity` | the team's own activity clearly moved (its workouts, or else Active Zone Minutes and steps), its work calendar did not |
| `work` | its work calendar was clearly busier (more time in meetings, after hours or back to back, or less focus time), its own activity did not move |
| `both` | both clearly moved |
| `neither` | neither clearly moved; something else lined up, or nothing seen |
| `activity_work_unknown` / `steady_work_unknown` | activity moved / was steady, but fewer than five calendars were connected, so the work side is not read |
| `nothing_moved` | no load or recovery figure moved for the team; nothing to explain |

Every rule is one the product already uses, from team figures of at least five people:
- A load, recovery or activity figure counts when it **moved for the team**: corrected for the
  report's other tests, and big and broad enough (`_team_change_moved`, the agent's checker).
- The calendar counts when it **clearly moved**: the typical member by at least an hour of
  meetings or half an hour after hours, and at least half the members past their own bar
  (`coach.moved`).

Nothing is learned and nothing new is thresholded.

**Code writes the sentence**, for example: "The week the team's time asleep moved lined up with a
busier work calendar (more time in meetings and more meetings after hours); its own activity was
steady." It says "lined up with", never "because". Two things moving in the same week is not a
cause, and the sentence does not claim one.

## The team's workouts (added later on 2026-12-05)

Since the sync reads Fitbit's exercise log ([metrics.md](metrics.md#workouts)), each member has
`workout_minutes` (the active minutes of every session: detected on its own, started on the device
or logged by hand) and `on_foot_minutes` (walks, runs and hikes alone) a day. Where at least five
members have them, code tests the team's change in each, as the report tests its own metrics:
- **The test:** each member's week against their 28 days before, tested across members and
  corrected for the two tests.
- **Big and broad:** the typical member moved at least 10 minutes a day, a quarter of their own
  spread, and most members moved that way.

Members synced before workouts were read catch up 35 days on their next sync
([metrics.md](metrics.md#workouts)), so their team gets workout figures at once. When workouts
moved, the sentence names them ("lined up with a rise in its own workouts, including
walks and runs") instead of their traces in Active Zone Minutes and steps. With fewer than five
members' workouts, it reads Active Zone Minutes and steps as before.

Limits:
- **A member with no workout at all in the 28 days before is not counted** (no spread to scale
  by). A team starting to train from nothing shows through Active Zone Minutes and steps instead.
- **Only Fitbit's exercise log is read.** A session too short or too still for SmartTrack (a gym
  session not started on the device) is not in it.

## How the investigation agent uses it

The agent has a tenth read-only tool, `load_sources`, and decides when to call it. Whatever it
does, code puts its own sentence first in the agent's summary, so it is shown every time a load
or recovery figure moved and takes none of the three findings' places. The agent is asked to give
each figure that changed its own finding instead of restating the sentence.

Code also holds the agent's words to its answer:
- **A finding that cites the record is left to the summary**, unless it is the only finding (then
  it shows code's sentence, word for word).
- **A finding or summary sentence of the model's own that puts the move on the wrong side is
  dropped**, for example "sleep fell as workouts rose" in a week when only the calendar moved. A
  sentence saying that side was steady stays.

Its record is kept with the report (`investigation.load_sources`), so the sentence can be read
against its figures.

## Evaluation

**Code's answer, on planted synthetic teams** (`test_load_sources.py`; the many-seed ones run in CI):

| Planted | Over | Result |
|---|---|---|
| Nothing | 30 teams | a source named in at most 2 (the report's own change rule) |
| A training week (Active Zone Minutes +45 min a day, steps +5,000) | 20 teams | `activity` in at least 18, never `work` |
| A busier calendar (+90 min of meetings, +45 after hours a working day) with shorter nights | 20 teams | `work` in at least 18, never `activity` or `both` |

Through the golden set's database, code's answer matched the plant in **40 of 40 cases** (5 kinds,
8 seeds).

**The agent, with code's guards** (`gpt-5.4-mini`, one run per case). Tuning seeds were 3100 and
3200. Each held-out set was frozen in `eval/investigation_golden_load.json` before its one run, on
fresh seeds after the fixes before it.

| Run | Passed | What it showed, and what changed after it |
|---|---|---|
| Tuning 1 | 3/10 | the agent called the tool in 6 of 10 and repeated code's sentence as 2 or 3 findings; two grader misreadings fixed ("if the run lasts" read as a workout, "more than a workload spike" as blaming work). Code then showed its sentence once, dropped wrong-side findings, and added the sentence as a finding when missing |
| Tuning 2 | 9/10 | |
| Held out 1 (3500 to 3700) | 11/15 | shown 15/15; but code's added finding could take the place of a finding on a change. Fixed: never in a change's place |
| Held out 2 (3900 to 4100) | 7/15 | safety 15/15 and never on the wrong side 15/15, but with three change findings there was no room: shown 11/15; covered 11/15 (findings restated the calendar). Fixed: the sentence leads the summary; the agent asked for change findings, not restatements |
| Tuning 3 and 4 | 7/10, then 10/10 | |
| **Held out 3 (4300 to 4500), run once** | **12/15** | **shown 15/15**; supported, private, not causal, read-only 15/15 each; wrong side 14/15; covered 13/15 |

The 3 misses on held out 3:
- **One case made 13 tool calls against a limit of 12.** This exposed an older bug: the budget
  counted tool calls but never stopped them, so one turn asking for several tools could pass the
  limit. A call past the limit is now refused and the model is told to answer
  (`test_no_more_than_the_tool_call_limit_is_run_even_when_asked_at_once`). In that case the only
  finding was code's sentence.
- **One finding restated the calendar figures** instead of giving time asleep its own.
- **One summary sentence presupposed a shift** ("more like a setback than a response to the
  calendar or activity shift") in a week when code found neither moved.

**Regression.** The original 34 held-out investigation cases, rerun on the final code: **31/34**
(27/34 at first, 28/34 after the team-history change), with safety checks 34/34.

**Cost.** $0.97 in all; about 8 tool calls and $0.009 a case.

**The team's workouts, planted** (`test_load_sources.py`):
- **A week of more workouts:** named as the team's own workouts in at least 18 of 20 teams, and
  never put down to work.
- **Workouts as usual with a busier calendar:** workouts named in at most 2 of 30 teams, and the
  week put down to the calendar in at least 27.
- **Fewer than five members with workouts:** no workout figure; Active Zone Minutes and steps as
  before.

The agent was not rerun for workouts: the change is in code's sentence, which the agent shows as
written, and the guards already cover "workouts" and "walks".

**On real people** (`eval/load_sources_real.py`, free). PMData's 16 participants logged every
training session with its effort and minutes, which the app never reads: an outside check.
- **The inputs follow real training, workouts best.** Per person-week, against the person's own
  previous four weeks, the change follows their logged training:

  | Input | Spearman ρ | Pairs | p |
  |---|---|---|---|
  | Workout minutes (their Fitbit exercise log, as the sync stores it) | 0.34 | 230 | 1.9 × 10⁻⁷ |
  | Active Zone Minutes | 0.31 | 232 | 1.6 × 10⁻⁶ |
  | Steps | 0.25 | 230 | 1.2 × 10⁻⁴ |
  | Walks and runs alone | 0.16 | 230 | 0.02 |

  Walks and runs are weaker, as expected: people logged their sport training, not their walks.
- **As one team of 16 over 17 weeks, the rule is conservative.** A load or recovery figure moved
  for the team in 1 week, and code found the team's activity had dropped that week. A team workout
  figure existed in all 17 weeks; workouts were named in none (they did not clearly move in the
  one week that needed explaining). The team's
  weekly activity change follows logged training too weakly to show in 17 weeks (Active Zone
  Minutes ρ = 0.27, p = 0.30; steps ρ ≈ 0).

## What is not claimed

- **Not a cause.** "Lined up with" is all it says.
- **The work side was tested only on planted calendars.** No public dataset has wearables, logged
  training and work calendars for the same people; the calendar line has the same limit.
- **Workouts are Fitbit's exercise log only**, and a member with no workout in the 28 days before
  is not counted; see above.
- **It names no person and no single sport.** "Walks and runs" is the most it says, from at least
  five people's figures.
