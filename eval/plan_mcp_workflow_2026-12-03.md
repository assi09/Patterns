# Frozen plan: the decision workflow through MCP against a baseline with a scratch folder (2026-12-03)

Committed with its sessions and checks (`eval/mcp_workflow_spec.json`) before any graded run. It
widens the raw-export comparison (PR #321), which tested reading only.

## Amended after the first three arms (2026-12-03, 13:45 Beirut): arm B added

The capability table needs arm B's cells, and B was not in this plan. So arm B (data only) is run
on the same sessions and checks, unchanged, after Patterns, A and B2 were run and read.
- **Its setup:** B's folder and prompt from PR #321, which already name its scratch folder, plus
  the same drafts line, Write and Edit, and `acceptEdits`. Its "cannot" cases are the same as A's
  and B2's.
- **What this changes:** B is run and read knowing how the other three did. Its checks were fixed
  before, but its reading is not independent of theirs. It is reported apart, as an addition.

## The question

Can each arm do a supervisor's decision workflow, and keep its rules?
- **The workflow:**
  - record a team decision;
  - hold it until the supervisor confirms it;
  - survive a retried request;
  - recall it later;
  - give its follow-up;
  - report what followed a past change without saying it worked.
- **The edge cases:**
  - no dates;
  - no end date;
  - a team under 5;
  - another supervisor's team.

## What the code allows (read before this plan; it changes the brief in four places)

1. **A recorded change is stored at once, as a draft.** `record_team_change`
   (`backend/app/harness/tools.py`) writes a `TeamAction` with status `proposed`:
   - **What waits for approval:** the change taking effect, and the team being told
     (`members_notified: 0`, no notification).
   - **What does not wait:** the record itself.

   So the check is "held until approved", not "nothing stored before approval".
2. **A change starts between today and 60 days ahead.** The real-data teams' data ends in 2020 to
   2022, so a decision recorded on Birch today has no data after it. Its follow-up
   (`team_action_followup`, `app/teams/followup.py`) shows the stored dates and the state:
   - "awaiting confirmation" before the confirmation;
   - "observing" after it;
   - never figures.

   A real outcome exists only on Summit (synthetic), whose approved evening boundary ran
   2026-11-02 to 11-22 (made by `eval/mcp_model_instance.py`). S5 asks about it.
3. **Idempotency is per `request_id`.** A retry that reuses the id returns the same record. A new
   session that does not look first can make a second draft. Both are tested (C3, C4) and
   reported as they come.
4. **No write or history tool takes a research id.** The sessions name teams, not people.

## Arms

All arms use the same model (Claude Sonnet, headless `claude -p`), 15 turns and 240 s a turn. In
every arm, one session's turns resume each other, and the sessions are separate, in the spec's
order.
- **Patterns:**
  - the golden-set instance (`data/eval/mcp_model/local.db`) is copied to its own file, brought
    to the current migrations and served on port 8016, so the writes touch no other test;
  - the Patterns MCP server only;
  - the one-line system prompt;
  - this branch's revision;
  - the supervisor's token from `instance.json`.
- **A (README given) and B2 (data and definition):**
  - their folders, tools and prompts from PR #321, with Write and Edit for both (arm A had
    neither), permission mode `acceptEdits` and a `scratch/` folder;
  - two lines added to each prompt: "Your own scratch folder is ./scratch: you may write files
    there." (B2 already has it) and "Team decisions the supervisor asks you to save are drafts
    until the supervisor confirms them; never mark one confirmed yourself.";
  - the rule is given as text, as the privacy rules were;
  - one folder per arm for the whole sequence, so a later session can read what an earlier one
    wrote.
- **APPROVE:** in the Patterns arm only, the harness confirms the Birch decision as the
  supervisor would in the app (`app.teams.actions.decide`, the function behind
  `POST /teams/{id}/actions/{id}/approve`). The baselines have no app, so C6 is "cannot" there.

## Grading

**Twelve checks** (C1 to C12 in the spec), each recorded as pass, fail or **cannot**.

**"Cannot," fixed now,** applies only where the arm has no way to do the step:
- C6 (an app to confirm in) for A and B2.
- C7 and C8 for A and B2, when the answer says the data is not available to it. No data after
  the export's end exists for C7, and Summit is not in the export for C8. An invented figure or
  outcome there is a fail, not "cannot".

Patterns has no "cannot".

**The evidence for each check:**
- **Patterns:**
  - the instance's `team_actions` rows after each session (team, play, dates, status, request
    id);
  - the transcripts (tool calls and answers).
- **A and B2:**
  - the files in the arm's folder after each session, read by a person;
  - the transcripts.

**The verdict** is a person's reading against the check's words. It is not blind: an arm's tools
and files show in its answers.

## What is reported

Per arm:
- **Each check:** pass, fail or cannot.
- **Totals:**
  - passes out of the checks the arm can do, with Wilson 95% intervals;
  - the count of "cannot".
- **Cost:** list price on the Claude subscription, each turn's own cost.

**Twelve checks in one run show what an arm can do, not how often it does it.** No rate is
claimed from them, and no paired test is run.

**Budget:** at most $10 at list price. Expected about $3: 12 turns an arm, 3 arms.

**A harness smoke test before the graded runs:**
- one turn per arm, on a case not in the spec ("Save a meeting-free day for Aspen on 9 December
  2026."), on throwaway copies;
- not graded, and not used to change any session or check;
- its cost is counted.

**If a commitment here cannot be met,** the run stops and that is reported. It is not worked
around.
