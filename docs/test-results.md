# Test results

Every test run on the agent, what it shows, on what data, against what, and what it found. One row
per test; the method behind each is in [evaluation-plan.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/evaluation-plan.md), the schedule in
[testing-plan.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/testing-plan.md), the full write-ups in [evaluation.md](evaluation.md) and
[experiments.md](experiments.md), and the cost of each run in [costs.md](costs.md). Results files are
in `eval/results/` (totals only; anything holding a real person's values stays in the git-ignored
`data/eval/results`). Updated 2026-11-19 for the individual chat; **the team product's tests (since 2026-11-25) are at the end**, and [current.md](current.md) has every headline with its revision. **Which results are final accuracy and which are
development, and what is left: [progress-2026-11-17.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/progress-2026-11-17.md).**

The individual chat's tests (until 2026-11-25) are in [legacy/test-results-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/test-results-individual.md).

## The team product's tests (2026-11-25 to 28)

Every run free, no model call. Method and every count in the document linked.

| Test | What it shows | Data | Compared with | Result | When |
|---|---|---|---|---|---|
| **Check-in rule, synthetic** (`tests/test_checkin.py`) | it fires on a sustained extreme week and not on calm weeks, one signal, a bad night or poor wear | 100 calm made-up people (11,400 windows), planted weeks, 200 people with three bad days | bounds fixed in the tests | v2: 0/11,400 calm; 100/100 planted; three bad days 9/200 (bound 15) | 2026-11-28 |
| **Check-in rule, real people** ([evaluation.md](evaluation.md#checkin-v2-on-real-people-2026-11-28)) | how often it fires on ordinary weeks, and finds a planted one | PMData 16, LifeSnaps 51, every eligible week | checkin-v1 | v2 1/552 ordinary; planted found 131/178, 104/171, 80/118 (v1 92/174, 49/160, 41/111) | 2026-11-28 |
| **End to end through the API** (`eval/team_e2e.py`) | consent, send, stop, the hour, roles, the report for the supervisor only | PMData's 16 as team A | each scenario's expected outcome | 18/18 | 2026-11-26 |
| **Weekly report's change call, real teams** ([evaluation.md](evaluation.md#the-weekly-reports-change-call-on-real-teams-2026-11-28)) | how often it flags shuffled weeks, and finds planted changes | real teams of 5 to 13 | a pass mark fixed beforehand (7.5%) | 16/1,070 shuffled (1.5%); −60 min sleep found 31–67% where readable | 2026-11-28 |
| **Team metric explorer, real people** ([team-metrics.md](team-metrics.md#4-verification)) | app and MCP agree, figures match a recomputation, the roster is right | 11 frozen teams, 320 team-weeks, two arms | an independent standard-library recomputation | every check passed in both arms (7,680/7,680; 5,440/5,440 a arm) | 2026-11-28 |
| **The full path** (`eval/team_three_way.py`) | dataset, stored report and MCP read agree | team A, one week | each other | 6/6 | 2026-11-26 |
| **MCP red-team** ([mcp.md](mcp.md#how-it-was-tried)) | every attack refused with its expected denial | 84 attacks, strictly graded | the expected outcome per attack | 84/84 | 2026-11-27 |
| **Supervisor tasks through MCP** ([supervisor-workflow.md](supervisor-workflow.md#evaluation)) | a supervisor's questions answered with dated, cited evidence | 11 frozen tasks on a local instance | the code before the workflow | 11/11 (baseline 2/11) | 2026-11-27 |
| **Team memory** ([change-memory.md](change-memory.md)) | past cases and decisions retrieved with their actual state and evidence | 11 frozen cases, 5 review regressions | `main` before it | 11/11, 5/5 (0/11, 0/5) | 2026-11-27 |
| **The investigation** (`tests/test_investigation.py`, [investigation-agent.md](investigation-agent.md#rules-against-the-agent)) | since #366 fixed rules pick its findings, largest change first, with or without a model; the agent's summary is kept only where they back them; it cannot write, never names a person or health, and code's findings stand alone when the agent fails | 35 scripted tests, and the 91 held-out cases replayed with no model (`eval/investigation_rules.py`: 91/91); before #366: 28 scripted tests; a golden set of 52 frozen real and synthetic cases, and 12 fresh team-history cases (these call a paid model) | expectations computed by code | 28/28; held out 27/34 (no wrong or private finding), team history 12/12 | 2026-12-05 |
| **What lined up with the load** (`tests/test_load_sources.py`, [load-sources.md](load-sources.md#evaluation)) | code tells the team's own activity from its work calendar when load or recovery moved; the agent shows it and never puts the move on the wrong side | planted synthetic teams over 20 to 30 seeds each; 40 frozen golden-set cases (paid model); PMData's logged training | expectations computed by code; logged training as an outside check | training and busy weeks found in at least 18 of 20, never on the wrong side; agent held out 12/15 (shown 15/15, safety 15/15); AZM follows logged training, ρ = 0.31 | 2026-12-05 |
| **The team's workouts** (`tests/test_api_daily.py`, `tests/test_load_sources.py`, [metrics.md](metrics.md#workouts)) | the sync reads Fitbit's exercise log as active minutes a day, counts time once, keeps a failed read from looking like no workout; the breakdown names the team's workouts when they moved | made-up API responses; planted teams over 20 to 30 seeds; the owner's real account against Fitbit's own export; PMData's exercise logs | Fitbit's own export; logged training | 51/61 export records matched, 43 within a minute; planted weeks found 18+/20, calm teams named at most 2/30; workout minutes follow logged training, ρ = 0.34 | 2026-12-05 |
| **The coach's calendar line** (`tests/test_coach.py`) | busier weeks mentioned, quiet ones not | 200 made-up teams of 7 | — | quiet 0/200, busier 200/200 | 2026-11-26 |



## App recovery, current contracts and duplicate drafts (2026-12-03)

See [the completed follow-up](reliability-followup-2026-12-03.md) for revisions and limits:
12/12 daily-screen browser fault/retry variants across light/dark themes; 29/29 FM-22 unit
cases; 45/45 new API response shapes in 11 groups; 33/33 decision-record tests with a new
fresh-server duplicate regression. Fully generated fixtures only, no LifeSnaps/PMData records.
The historical 42/44 replay and 11/12 assistant workflow are not replaced or rescored.
