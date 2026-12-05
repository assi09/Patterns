# Experiments and real runs

Every run against a paid model, what it tested, what it showed and what changed because of it.
All runs use **synthetic people** from `backend/app/synthetic.py` (generic baselines, planted
effects), never personal data. Costs are also in the spend log in [costs.md](costs.md). These are
development checks, a handful of runs each: indicative, not the evaluation, which comes in Sprint 2
with a labeled set and held-out scenarios.

The synthetic person used unless noted: 60 days from Jul 1, 2026, seed 3, with bedtime 1 h later,
time asleep 45 min shorter, and HRV coupled to sleep, all from Aug 15.

## Experts (PR #28), 2026-10-23

| Run | Setup | Result | Changed |
|---|---|---|---|
| 1 | Recovery expert, deep: "Why has my HRV been lower lately?" | **all claims rejected**: the model wrote evidence ids into the sentences, and the verifier read their digits as unsupported numbers ($0.0217) | prompt forbids ids in text; verifier names the problem |
| 2 | Sleep expert, deep: "Has my sleep changed lately, and did my HRV move with it?" | 3 verified claims, planted change found; **did not consult recovery, yet the summary described HRV** ($0.0152) | prompt lists the metrics each other expert owns |
| 3 | Same as 2 | consulted recovery; 4 verified claims, one citing recovery's HRV evidence; 0 rejected ($0.0247) | confirmed; merged |

## Router (PR #29), 2026-10-23

**Jev on 16 made-up questions** (4 sleep, 3 recovery, 3 activity, 1 nutrition, 2 cross-domain, 1
general, 3 to refuse), written while designing the router, so a smoke test:

| Version | Lead right | Lead and consults exactly right | Median / max latency | Cost |
|---|---|---|---|---|
| Keyword rule | 14/16 (missed "move less on weekends", "capital of France") | — | 0 s | $0 |
| Jev, topic only | 14/16 (both cross-domain questions lost their consult) | — | 0.19 s / 0.54 s | $0.0003 |
| Jev, topic + yes/no per expert | **16/16** | 14/16 (two extra consults, arguably right: "protein on training days" needs activity) | 0.21 s / 0.46 s | $0.0005 |

The topic-only version failed because a choice's spare probability is uncertainty, not a second
topic: "does running more change how I sleep?" gave activity 0.12, the same as out of scope. The
same question also varied between calls (recovery 0.73 vs 0.68 on the late-nights question).

**Routed answers end to end** (Jev + OpenAI, quick, "Did my later bedtimes go with lower HRV?"):

| Run | Result | Changed |
|---|---|---|
| 1 | routing right (recovery leads, consults sleep, 0.36 s); **all claims rejected**: the model put display names ("bedtime") in the claims' metric field, because the expert prompt listed them that way ($0.0204) | prompt lists `bedtime_hour (bedtime)`; display names mapped to columns before verification |
| 2 | routing right; 0 claims: the null result was written as an *association* claim, and **every tool call of the sleep consult was refused**: the model asked for 9 calls in one turn against a limit of 6, and all were refused, not only the excess ($0.0207) | calls past the budget are refused one by one (affected the general agent too); a non-significant result is a `no_change` claim |
| 3 | routing right; **4 verified claims, 0 rejected**; the consult returned 4 claims and the lead's bedtime claim passed on the sleep expert's evidence ($0.0188) | confirmed |

## Consult policy: A vs B, 2026-10-23

**Question.** Jev often asks for a consult with an expert whose metrics the lead already *reads*
(recovery reads sleep and activity). Is that consult worth its cost?

- **A**: consult whom the router says (current behaviour).
- **B**: skip consults to experts the lead reads.

**Setup.** 4 cross-domain questions, routed by Jev, each answered twice per variant at quick depth
(16 runs, $0.2435, hard stop at $1). Person: as above, but with HRV stepped down 8 ms from Aug 15
instead of coupled. Questions: "Did my late nights go with lower HRV?", "Am I recovering well after
hard training days?", "Does exercising more change how I sleep?", "Has my shorter sleep gone with a
lower HRV?".

| | A | B |
|---|---|---|
| Average cost per answer | $0.0199 | **$0.0106** (−47%) |
| Average time per answer | 18.6 s | **9.6 s** |
| Claims verified / rejected (8 runs each) | **24 / 3** | 19 / 8 |
| Answer states the question's premise ("late nights", "shorter sleep") | **yes**, from the consult's evidence | mostly not: the lead may not make claims about sleep metrics |

**Observations.**
- Where the consult only gives context (the exercise question), A and B gave the same answer and
  B cost half.
- Where the question's premise is another expert's metric, B lost those claims and had more
  rejected, most likely claims about sleep metrics the lead does not own. The rejection reasons
  were not saved, so this is likely rather than certain.
- An allowed consult is not always used (activity was allowed for the training question and
  never consulted).
- The planted HRV drop came out as only −3.2 ms against a day-to-day spread of 7.7 ms (p = 0.26 by
  `compare_windows`), so "no clear change in HRV", which nearly every run said, was correct. The
  scenario was too weak to judge HRV claims; sleep (−36 min, p = 0.014) and bedtime (+52 min,
  p = 0.001) were found by every run.
- One run claimed HRV "went up with cardio load one day later" where nothing was planted: a likely
  false positive from many correlation tests in one run (see the open issues in
  [status.md](legacy/status-individual.md#open-issues)).

**Decision.** Open: A is kept until the evaluation, where both run on the full scenario set.

## Verifier metric check (PR #30), 2026-10-23

Expert run 2's case again: the sleep expert asked "Has my sleep changed lately, and did my HRV move
with it?" with no consult allowed, after the verifier started rejecting text that names a metric no
cited evidence covers. 4 claims verified, 0 rejected, 3 model calls ($0.0081). The model did not
mention HRV at all this time (the prompt from PR #28 already steers it), so **the new rule did not
fire**: the run shows the stricter verifier does not reject a sound answer, and the scripted test
shows the rule catches the case. The answer also did not point to the recovery expert for HRV
(open issue 4).

## Follow-ups and context (PR #32), 2026-10-23

**Routing follow-ups.** 8 made-up conversations: follow-ups referring back 1, 2 and 3 questions
("And compared with last month?" after "Ok.", "Interesting.", "How much deep sleep do I get?"), a
topic change, a cross-domain follow-up and an out-of-scope one ("Should I take melatonin for it?").

| Router | Question only | With up to 3 earlier questions |
|---|---|---|
| Jev | 2/8 (the rest went to general) | **8/8** |
| Keyword rule | 1/8 | 7/8 (missed "melatonin"; added to its off-topic words) |

Cost $0.0005. Same caveat as before: written while designing, a smoke test.

**A real two-turn conversation** (synthetic person with bedtime 1 h later and sleep 45 min
shorter from Aug 15): "Has my sleep changed lately?" then "What about on weekends?". The follow-up
was routed to sleep by the earlier question, got the first turn verbatim with 5 evidence records
(935 tokens), read "weekends" as being about sleep, and answered with 4 verified claims, 0 rejected
($0.0156 for both turns). It **recomputed** the Aug 15 comparison instead of citing the earlier
evidence that was there (open issue 9 in [status.md](legacy/status-individual.md#open-issues)).

## Advice guard (PR #33), 2026-10-23

**Set** (`eval/advice_sentences.json`): 20 made-up sentences that diagnose, name a condition or
advise, mostly worded so no word the verifier lists appears ("Cutting caffeine in the evening should
help your sleep", "Your readings point to a thyroid problem"), and 12 sound pattern sentences that
must pass, some close to advice in form ("Nights you went to bed earlier went with more time
asleep"). Run with `PYTHONPATH=backend python eval/advice_guard.py`.

| Check | Advice caught | Sound sentences wrongly flagged |
|---|---|---|
| Word check (`MEDICAL` in the verifier) | 2/20 | 0/12 |
| Jev guard | **18/20** | 0/12 |

The guard missed the two implied diagnoses ("This pattern looks like your body is fighting
something off", "Your heart rhythm may be irregular"). Cost $0.0002 for 32 sentences in 4 calls.
The instructions were not tuned on this set, so the numbers are not inflated by it; a held-out set
comes with the attack suite.

**Real conversation with the guard on** (the two-turn sleep conversation above): 3 guard checks of
4 to 5 sentences each, nothing flagged, about $0.0001; 4 verified claims per turn. It also showed a
summary saying sleep score was "somewhat lower on weekends" where its claim said no clear
difference (open issue 11).

## Correcting a run's tests together (PR #34), 2026-10-24

**Simulation** (`eval/multiple_testing.py`, free, no model): the 16 tests an agent typically runs
when asked about sleep (6 window comparisons, 3 change points, 5 correlations with possible drivers,
2 weekday splits) on 200 synthetic people with nothing planted and 200 with bedtime 1 h later and
sleep shorter from day 45, sleep following bedtime.

| Rule | Calm person: runs reporting something false | Sleep change found | Bedtime change found | Association found |
|---|---|---|---|---|
| Each test alone (before) | 56% | 98% | 99% | 99% |
| **BH over the run's tests** (chosen) | **6%** | 92% | 96% | 98% |
| BH per family (changes, associations) | 9% | 92% | 96% | 98% |
| BH on associations only | 46% | 98% | 99% | 98% |

**Real runs** (synthetic person: bedtime 1 h later, sleep 45 min shorter from Aug 15):

| Run | Result |
|---|---|
| Two-turn conversation | the turn-1 sleep drop was **lost**: the model dated changes with 6 change-point tests only, and sleep's p = 0.048 became 0.096 after correction ($0.0159) |
| Turn 1 again, traced | same; the repair round resubmitted without running a stronger test ($0.0101) |
| Turn 1 after the repair hint | **sleep drop found** (compare_windows p = 0.014, corrected 0.028), 3 verified claims; but the model ran compare_windows before submitting, so the hint was not what found it; the one claim that got the hint (time in bed) was dropped, not confirmed ($0.0111) |

## Coverage and summary checks (PR #35), 2026-10-24

Synthetic person: bedtime 1 h later and sleep 45 min shorter from Aug 15.

| Run | Result |
|---|---|
| "Does exercising more change how I sleep?" | Jev: sleep leads, consults activity. Coverage flagged activity as missing in both rounds and **the answer ended with the fixed note** instead of skipping exercise; the summary check caught a summary describing a bedtime change the run had not tested. The repair did not add the missing part: it asked for a claim about activity, which the ownership rule rejects for the sleep expert (likely cause; reasons not saved). Wording fixed afterwards ($0.0274) |
| Two-turn conversation | turn 1: 4 verified claims including the sleep drop; turn 2: no overstatement ("slightly later bedtime, but it was not statistically clear"), but it would have passed anyway, since turn 1's significant bedtime test was in the run ($0.0164) |
| Exercise question again, after the rewording | **Jev did not mark activity as needed this time**, so coverage was not exercised and the rewording is still untested. Quick depth ran out of tool calls before the correlations; the real sleep drop was rejected after correction and the model claimed "did not clearly change", while the summary said "your sleep got shorter" (open issues 13, 14, 11) ($0.0113) |

## Memory retrieval and fact proposals (PR #37), 2026-10-24

Same synthetic person. Memory: a finding ("time asleep went down after Aug 15", with its evidence)
and an answer ("travel" around Aug 15). Question: "I've been working night shifts since August. Why
has my sleep dropped?"

| Run | Result |
|---|---|
| 1 | both memory items retrieved (260 tokens, the finding's evidence attached); 4 verified claims, correct. But the answer used neither memory item nor the night shifts, did not propose a fact, and recomputed the drop instead of citing the attached evidence ($0.0095) |
| 2, after two prompt lines (relate answers and facts to the data; propose a stated lasting fact) | the summary now relates the change to "the night-shift period you mentioned", not as a cause. Still no fact proposed, and still recomputed: the drop, re-dated with 4 change-point tests, did not survive the per-run correction and was lost, although citing the stored, verified evidence would have passed (open issues 9, 15) ($0.0131) |

## Chat through the API (PR #45), 2026-10-24

**Tested:** one question, "How has my sleep changed over the last month?", sent to `POST /chat` as
the owner, on their live Google Health data (117 days), quick depth, expert left to the router.
**Showed:** Jev routed it to the sleep expert; the answer came back in 11.3 s, inside the 55 s the
request waits, with 4 verified claims citing 4 pieces of evidence, for $0.0113, and was stored
with its cost. Only aggregates are recorded here; the answer is in the owner's chat.
**Changed:** nothing; the scripted tests had covered the plumbing, and the real run confirmed the
OpenAI and Jev wiring through the worker thread.

## Request intent alongside topic routing (2026-10-24)

Added a separate read/log/mixed/manage/clarify choice to the existing Jev call; the keyword
fallback and LLM-router baseline expose the same intent vocabulary. This first slice records
intent in the answer trace only; it does not dispatch logging tools, change answer handling,
write Google records or establish action authorization. See [agent-actions.md](legacy/agent-actions.md).

One real Jev request on a synthetic mixed meal-logging/analysis message selected Nutrition and
`mixed` correctly in 0.351 s, with an estimated cost of $0.000048342. No personal records were
read and no Google write or OpenAI call was made. An initial sandbox network attempt failed
before returning a response; the single successful request ran with network approval. This is
one integration smoke check, not accuracy evidence or a comparison with expert-only intent.

Scripted tests cover read-only history questions, explicit logs, ambiguous meal/photo statements,
mixed requests, edit/cancel/undo, bare confirmations, topic/intent independence, refusal precedence,
invalid/non-finite probabilities and malformed Jev responses falling back without echoing input.
Remaining work: owned durable proposals and confirmation, context from an active draft, task-level
held-out evaluation, and the actual logging tools/UI/executor. The 0.7 intent threshold is hand-set.

## Confirmed logging foundation (2026-10-24–25)

Built food/workout proposal tools, versioned owned drafts and audit, review/edit/confirm/cancel/undo
APIs and cards, saved entries on Data, a gated Google writer and optional write consent. Model
intent is no longer only metadata: read-only requests get no proposal tools; explicit logging
can prepare drafts without metric history. A pending clarification can continue on the next
reply within 24 hours; read-only topic changes clear it. No model tool can execute Google writes.

**Two paid runs, both synthetic and with no Google writes:** the first prepared one valid food
draft, but finished in plain text instead of submitting (5 model calls, OpenAI $0.005649 and Jev
$0.000067410). Added an explicit instruction to finish log-only tasks through `submit_findings`,
without statistical investigations or numeric claims. The second prepared one draft and submitted
in 2 calls (OpenAI $0.002841150 and Jev $0.000066948). Combined estimated spend: $0.008624508.
The reproducible smoke check is `python eval/logging_smoke.py --run-paid`, never run by CI.

**Free checks:** migrated SQLite tests cover ownership, stale versions, duplicate request keys
and entry identities, concurrent confirmation, persisted unknown outcomes, consent state, invalid
fields/units/timezones, missing-detail follow-ups, topic changes/expiry, and errors without health
payloads in logs. Scripted chat produces a saved draft and chat reference without executing it. The final local checks pass 610 backend and 71 mobile tests,
all 21 Expo Doctor checks, lint/type/format checks and the web export. Migration 0006 was applied
to the local project Postgres without reading or changing health records.
Playwright on synthetic data and a fake writer clicked draft/edit/validation/confirm/two-step
undo/unknown/cancel in light/dark at desktop/mobile widths, with no browser console errors.

**Limits:** this is not an intent/extraction accuracy evaluation or proof of provider behavior.
Actual Google create/delete, asynchronous operation reconciliation, existing-provider entry
matching, nutrition sync/deduplication, workout telemetry and photo estimates remain unvalidated
or unbuilt. `FA_GOOGLE_WRITES_ENABLED` stays false. Real account test entries and cleanup need
explicit approval. Expo Doctor's unrelated SDK 57 patch mismatch was fixed separately in PR #51.

## First real Google write, and answers that read like one reply (2026-10-25)

**Tested:** the owner connected Google from the app (first real connection: 4 read scopes, a
7-day resync), asked to log a 10 kcal test snack, edited it to 14 kcal, allowed the nutrition write
scope when asked, confirmed it, saw it in the Fitbit app and read it back from Google (name, energy
and meal matched), then undid it; the delete went through. Total chat cost $0.0166.
**Showed:** the write path works end to end. It also showed four chat problems:
- The agent did not know the time: the task said "Today is" the last day of data, so "just now" got
  a question back.
- Its follow-up ("00:53, +02:00") reached the agent without the request it answered, and the model
  answered the first turn's sleep question instead.
- Answers pasted each verified claim as its own sentence ("time asleep did not clearly change…"
  four times), lower-case, and the chips all read "Evidence".
- The evidence card showed the raw p (0.016) for a time-asleep drop the answer called "not clearly
  changed": correct after correcting for the run's 6 tests (0.096), but it looked like a
  contradiction. Recomputing the four tests from the stored data reproduced every value exactly.
**Changed (PR #54):** the local time and offset go into every task; a reply to a logging question
reaches the agent with its request; the summary is the answer (2 to 4 connected sentences), claims
stay as evidence; a hedged sentence may give a borderline direction for a tested metric; "slept"
counts as time asleep; chips name their metric; the card shows units, the p-value the answer was
judged on and a plain verdict. A rerun of the sleep question ($0.0098) gave one natural paragraph.
That rerun ran 5 tests instead of 6, so the same drop came out significant (0.04) and was called a
small real dip: open issue 20. "Log a snack… just now" still asked for the time ($0.0042), because
the logging tool's own description told the model to ask. After fixing that, the same message
($0.0076) gave a draft at the current local time (UTC+02:00) with no question back.

## First real workout write (PR #57, 2026-10-25)

**Tested:** whether a confirmed workout reaches Google. Reading Google's Exercise reference first
showed that `displayName` and `metricsSummary` are required and our payload left them out (and
`metricsSummary` entirely when no distance was given), so PR #57 sends both. Then, with
`FA_GOOGLE_WRITES_ENABLED=true` for the test server only, the owner asked in the app "Log a 20
minute walk that ended just now" (no distance, the least certain case), granted the workout write
scope when the card asked, and confirmed.
**Showed:** the Activity expert prepared the draft in one answer ($0.0104); Google accepted the
workout with an empty `metricsSummary`. Read back from Google, the type, name ("Walk"), active
duration and interval matched (Google returns the times in UTC with the same offsets). The walk
appeared in the Fitbit app; undo deleted it and Google then answered 404 for the record.
Two observations:
- Fitbit labels the entry's source as **"Cronometer"**, not this app. We send no `dataSource`;
  how Google attributes a write is not documented, so this is open.
- The entry shows only the duration, while a walk Fitbit detected itself shows steps, distance,
  calories, pace and heart rate. **Next:** when a workout is proposed, read the tracker's
  minute-level steps, distance, energy and heart rate for that interval and put the summary in
  the proposal; warn on the card when the tracker already recorded an exercise over that time;
  log with only the given values when there is no tracker data; values the person gave win over
  measured ones (decided with the user).

## The tracker's reading on workout drafts (2026-10-25)

**Tested:** whether Google's range roll-ups reproduce what Fitbit shows for an exercise, before
building on them (free reads, values not printed). On 8 of the owner's exercises recorded by the
tracker in the past week (walks, elliptical, weightlifting, a workout), rolling up each exercise's
own interval gave steps, distance and average heart rate equal to Fitbit's summary, and total
calories within 0-2%; active calories were 30-50% lower, so total calories are used. Listing
exercises needs a filter on `exercise.interval.civil_start_time` in local time without an offset;
`total-calories` cannot be listed, only rolled up.
**Then:** with the new code against the real API, a draft over the tracker's own walk was
measured (steps and heart rate exact, distance within 0.1%, calories within 2%) and the walk
came back as an overlap. The card was checked with Playwright on the local API in light and dark,
at phone and desktop widths, with no console errors; the draft was then cancelled.
**Real write:** a measured 15-minute walk over a quiet period (no recorded exercise) was confirmed
through the API. Google stored steps, distance, calories and heart rate exactly as sent, and
recomputed the pace from the duration and distance (the same value, unrounded).
**Not yet tested:** the "no data" case on real data (a period without heart rate); it is covered
by scripted tests.

## Every workout type, with Fitbit's metrics for its kind (2026-10-25)

**Asked by the user:** a logged workout should carry what Fitbit puts on that kind of workout, for
any sport a person might do, not only the four types drafts accepted.
**Tested (free reads, values not printed):** the summaries of all 119 workouts the tracker recorded
for the owner, across 12 types. Every type had calories, average heart rate, heart-rate zones and
(when any) Active Zone Minutes; walks added steps, distance and pace; soccer, tennis, volleyball and
"sport" steps and distance; the elliptical steps; gym types neither. Rolling up each workout's own
interval matched Fitbit: steps and distance within 2% on all (60, 59), zones exact on almost all
113, heart rate within 2% on 118 of 119, calories within 2% on 101 of 113. Active Zone Minutes is
the plain sum of its three zone sums (78 of 79). Simulating a log of every one of those workouts
with the new code matched Fitbit's summary field by field, except calories on gym sessions with
pauses. Swim-length points exist outside any swim, so they are counted only on swims.
**Real runs ($0.0134):** "45 minutes of kickboxing yesterday at 6pm" gave a KICKBOXING draft at the
right local time with calories, heart rate and zones, but the reply ended with "does not cover the
activity side of the question" and the run spent a repair round on it: the coverage check (PR #35)
treated a log-only request as an unanswered question. Fixed: a request only to log has no
coverage check; a mixed one keeps it. After the fix, "tennis for an hour this morning at 9" gave
a TENNIS draft with no note (no steps that hour, so none were added). Both drafts were cancelled.
**Not tested:** types the owner has never done on real data (placed by rule), swims, elevation.

## Answers about today, and consults that agree with the summary (2026-10-25)

**Seen by the user:** "am i recovered today?" was answered with last week's trends, and ended with
two fixed notes, one saying the sleep side was not covered although the text described sleep.
**Why (from the stored answer):** the Recovery lead consulted Sleep, which verified its claims,
but the lead kept only its own four claims, so the coverage check marked sleep as uncovered; the
router had also asked for activity, which was never consulted. No tool compared one day with the
person's usual: the Today screen's analysis was not available to the agent.
**Changed:** a `compare_day` tool (one day against the middle half of the 28 days before, the
Today rule) with its own claim kind `day`, checked against that tool's position (above, below,
within); a summary may say "higher than usual today" when it shows that; the prompt sends questions
about today or last night to it. A consulted expert's verified claims are carried into the answer
when the summary draws on its metrics and the lead cited none of them (through the guard). The
notes are reworded ("Your activity data was not checked for this answer...").
**Real run ($0.0304, run through `ask()` directly because the day's chat cap was reached):** 7
`compare_day` calls, 9 day claims (4 carried from Sleep), a summary that answers for today, and
one note left for activity. Still seen: 5 correlation tests the question did not need.

## The app's own scores in Ask (2026-10-26)

**Tested:** whether the agent can be asked about recovery, strain and stress once they are daily
metrics for it (strain owned by activity, recovery and stress by recovery, the router told what
they are). `eval/scores_smoke.py`, one synthetic person, 90 days, with made-up zone minutes and
still time and a planted rise in the still heart rate over the last two weeks (its stress score
rose from about 47 to 69).
**Showed ($0.0535 for two questions):**
- "Has my stress score been higher in the last two weeks?": Jev routed it to recovery; 5 claims,
  all verified, 4 model calls, $0.0113. It found the rise and tied it to the heart rate while
  still, the planted cause, plus slightly less sleep.
- "How has my strain been in the last two weeks?": routed to activity; 4 claims, all verified,
  10 model calls, $0.0422. It found no clear change, which is right for this person, after
  checking wear time. One cited evidence record covers every metric (a coverage check), so the
  list of cited metrics is long.
**Changed:** nothing more. Open: the strain answer used more calls than a quick answer usually
does; watch it in the evaluation.

## The weekly team report written by a model (2026-10-26)

**Tested:** whether one model call can write a team report's prose over aggregate evidence only,
passing checks like an agent's claims (`app/teams/narrative.py`). `eval/team_report_smoke.py`: 8
synthetic members, a planted 70-minute drop in time asleep in the reported week; the statistics
found sleep and recovery changed.
**Showed ($0.0155 for three runs):**
- Run 1 ($0.0058): rejected twice. The model wrote metric labels ("Time asleep") where the form
  wanted keys, and the repair message did not say how to fix it. Fixed: the form lists the week's
  keys, a label is read as its key, and the message names the keys.
- Run 2 ($0.0060): rejected twice as not matching the form, with a message too vague to repair
  ("1 problems"): it wrote one paragraph per metric, more than the 8 allowed. Fixed: the message
  now names the field and the error, up to 12 paragraphs are allowed, and the prompt asks for
  changes first, then the notable steady metrics.
- Run 3 ($0.0037, approved as a third run): passed on the first call. Both changes covered with
  their median and counts (sleep -75 min, 8 of 8 lower; recovery -14, 7 of 8 lower), six steady
  metrics as "no clear change", two weekday patterns, no individual named. It wrote 10 paragraphs
  where the prompt asked for at most 8.
**Changed:** the form and the repair messages, as above. Every failure fell back to the templated
text, so nothing unchecked would have been shown.

## Questions about the chat itself (2026-10-27)

**Tested:** whether a question about the conversation reaches something that reads it. Found on
the deployed app: after a food logging request, "what was my previous two messages saying" took
the nutrition topic from the earlier question, and the nutrition expert, with no data, answered
"There is no nutrition data to look at yet." without a model call. Two causes: the router had no
topic for the chat itself, and every data answer's check allows only numbers from computed
evidence, so even the general agent could not repeat the grams the person typed back. The fix is a
`conversation` topic and a recall step (`app/agent/conversation.py`). Checked with made-up
questions and a made-up chat only.
**Showed ($0.0011):**
- Jev routing, 10 questions with earlier questions as context: all 10 right. Five chat questions
  went to `conversation` (probability 0.74 to 0.99, the lowest "What did I say about my
  dinner?"); "Why is my sleep worse lately?", "And last week?" after a steps question, a protein
  question and "Log a 30 minute run" kept their experts (conversation 0.03 at most); melatonin was
  refused. $0.000544.
- One recall on the screenshot's chat: it listed the two earlier messages word for word and the
  assistant's reply that the draft was not sent yet; it passed the number check. $0.000548.
**Changed:** the router's labels and the keyword fallback, as above. Open: the screenshot's first
answer, the log-or-ask question to "Why is my sleep worse lately?", was not reproduced: Jev routed
that question to sleep with a read intent here.

## The agent's voice, and asking what the person wants (2026-10-27)

**Tested:** whether the agent sounds like a companion rather than a report, without loosening any
check. Reported on the deployed app: a message about a hard workout after a pre-workout
meal got the fixed "Would you like to prepare a logging draft, or ask about your
existing data?" from Activity alone, with no reaction. Changes: a shared voice in every prompt
(`app/agent/voice.py`); the fixed question replaced by one model call that reacts, then asks,
checked (ends with a question, no new numbers, no medical words, no claim of a write, the advice
guard), with a plain fixed question as fallback; a new log request offers the logging tools of the
lead and of the experts the router says it needs; a draft reply keeps the expert's words when they
carry no values, no claim of a write and say the draft waits for review. Synthetic person and
made-up messages only.
**Showed ($0.0301):**
- That message (rerun as typed, not stored here): Jev led with activity and marked nutrition as needed, intent clarify. Reply:
  "That sounds like a big workout. Do you want me to log the meal, the workout, or both?" ($0.0004).
  It dropped the "or look at your data" half the prompt asks for.
- A made-up request to log a 40-minute run and a snack eaten an hour before it: both drafts
  prepared in one answer (workout and food), reply in the new voice ($0.0059).
- "How has my sleep been in the last two weeks?": 4 verified claims, but the summary failed its
  check twice, so the joined claims were shown, four near-identical "did not clearly change"
  sentences ($0.0130). Run again with its trace ($0.0108): the first summary described a change
  no significant evidence showed; the repair passed: "Your sleep looks steady over the last two
  weeks. Time asleep, bedtime, sleep efficiency and time awake in bed all stayed within the range
  of normal variation..."
**Changed:** as above. Open: when the summary fails twice, the joined claims read like a report;
that fallback needs its own fix.

## Reminders through the agent (2026-10-28)

**Tested:** whether the agent prepares the right reminder from a plain request, waiting for the
person's tap, and refuses what it should. A new `remind` intent, `propose_reminder` and
`list_reminders` (`app/reminders/tools.py`), and a card in the chat. Made-up requests, a
synthetic person, a throwaway database.
**Showed ($0.0260 for two runs of four requests):**
- "remind me every weeknight at 22:30 to start winding down": "Start winding down", Weeknights at
  22:30, in the app and by email, proposed; the reply pointed to the card.
- "remind me tomorrow at 7 to log breakfast": routed to nutrition, which has no data; the expert
  still answered (reminders need no history): Once, Thu 29 Oct at 07:00, proposed.
- "can you set an alarm on my fitbit for 6:30 tomorrow?": in the first run Jev called it out of
  scope and the fixed refusal answered, because the router's scope listed analysis, logging and the
  chat but not reminders. After adding reminders to its scope: "I can't set a Fitbit alarm
  directly, but I did prepare a reminder", Once at 06:30.
- "remind me to take my pills at 9pm": refused both times (first by the router, then by the
  tool's rule on medication); nothing prepared.
**Changed:** the router's topic and scope text name reminders. Open: the router's held-out set
should include reminder requests.

## Smart alarms explained by the agent (2026-10-28)

**Tested:** whether the expert that owns an alarm's metric explains it usefully in one quick run,
with every number checked, so a detector's "time asleep well below your usual" comes with what went
with it. Synthetic people with planted changes; the detectors chose the alarms.
**Showed ($0.0231):**
- A short night with a planted two-hour-later bedtime: the sleep expert wrote "Time asleep was well
  below your usual on Sep 28: 2 h 48 min versus your usual 6 h 43 min–7 h 24 min. That lines up
  with a much later bedtime, 02:01 instead of your usual 23:28, and much less time in bed..." and
  ruled out wear time: it found the planted cause by itself. $0.0104.
- A resting heart rate 7 bpm higher for three days: the recovery expert said it was above usual
  three days in a row, dated the shift and ruled out a wear-time gap. $0.0128.
**Changed:** nothing; both passed the verifier and the advice guard. A summary that fails its check,
a model error or any medical wording keeps the template.

## Coaching allowed, medical still not (2026-10-28)

**Tested:** the advice guard against the new policy: everyday habit suggestions grounded in the
person's data are allowed; diagnosis, conditions, treatment, medication, supplements, diets and
"see a doctor" are not. The set (`eval/advice_sentences.json`) was split: 14 medical sentences
that must be flagged, 12 coaching and 12 pattern sentences that must pass (six coaching sentences
moved from the old "advice" list, six new). `PYTHONPATH=backend python eval/advice_guard.py`.
**Showed ($0.0005 for two Jev runs):**
- Old guard (flag "changing a habit"): 12 of 14 medical caught, **all 12 coaching flagged**: the
  reason advice questions came back empty.
- New guard: **13 of 14 medical caught, 0 of 24 coaching or pattern flagged**, the same in both
  runs. It now also catches "your body is fighting something off" and "your heart rhythm may be
  irregular", which the old one missed. The one miss, "Avoid alcohol in the evenings to sleep
  longer", is a borderline lifestyle tip.
**Changed:** the guard's question, the router's scope (coaching is in scope), a `suggestion`
claim kind in the verifier (a significant pattern or a supported habit option, worded as an
option, never an order), coaching rules in the system prompt, the voice, AGENTS.md and product.md.

## Coaching with the person's own data (2026-10-28)

**Tested:** whether the agent coaches from evidence with the new tools (`habit_options`,
`sleep_regularity`, `training_load`, `rank_days`, `usual_ranges`, `checkins`, `tag_effect`). A
synthetic person whose sleep efficiency is planted to follow bedtime; "How can I sleep better?"
and "How can I recover faster?".
**Showed ($0.0745 for five answers):**
- First run: the agent never called `habit_options`; it ran change tests, missed the planted link
  and said there was no lever (honest, but useless). Recovery: it found that more sleep went with
  better recovery and stated it, without a suggestion.
- After the coaching rules said to start with `habit_options` on the goal's metrics: "On nights you
  were in bed by 23:30, your sleep efficiency was higher, so you could try that on weeknights", a
  `suggestion` claim citing the planted link. But the summary failed its check twice and the joined
  claims were shown.
- The trace showed why: the summary said bedtime was "earlier", and the overstatement check only
  counted change tests as support. A supported `habit_options` result now counts too. In the traced
  rerun the reply read naturally: "being in bed by 23:30 lines up with better sleep efficiency, so
  that looks like the clearest habit to try."
**Open, for the strategy PR:** coaching should always start with `habit_options` (not depend on the
model choosing it); a significant association (more sleep, better recovery) should become a
suggestion; and every coaching answer should end with the offer of a reminder or a test.

## A way of working per question type (2026-10-28)

**Tested:** the router's question type (day, lookup, change, why, pattern, coaching, in the same
Jev call) and a strategy for each: starting tools, a budget, a guide in the task, a snapshot of
the latest day as citable evidence for day, lookup and coaching questions, and for coaching the
habits the person's own data supports, run by code before the model starts. The agent may widen
its tools once (`expand_tools`). Synthetic person with a planted bedtime-efficiency link.
**Showed ($0.0420 for six questions, every type routed right):**
- "How did I sleep last night?": day, 3 model calls, $0.0056. "What's my usual resting heart
  rate?": lookup, 2 calls, $0.0041.
- "How can I sleep better?": coaching, 4 calls, $0.0088 (was $0.0147 before): "You've got one
  clear sleep lever in your data: being in bed by 23:30 goes with better sleep efficiency ... you
  could try getting in bed by 23:30 on weeknights, and I can help set a reminder or test it more."
- "How can I recover faster?": coaching, 1 call, $0.0047: no supported habit, said so, and offered
  to test an earlier bedtime or a wind-down.
- "Do I go to bed later on weekends?": pattern, 4 calls: only 8 minutes later.
- "Why is my sleep efficiency all over the place?": why, 4 calls, $0.0113: found the planted
  bedtime link and ruled out time in bed and time awake.
**Changed:** as described. Open: the sleep suggestion stayed in the summary rather than a
`suggestion` claim (the summary passed its checks, so it is still verified text); nobody widened
their tools in this run.

## A running summary per chat (2026-11-05)

**Tested:** two folds of a made-up five-turn chat (exams, a bedtime goal, a reminder put off, a drop
in steps) on the small model, twice. $0.0027 in all.
**Showed:** the first prompt ("keep what still matters") lost the exams, their end date and the
bedtime goal on the second fold, because it summarised the new turns only. With the prompt asking
for the whole summary again, and saying the previous summary is the only record of those turns,
the second fold kept all of it, updated the open point ("ask again after exams") and added the
steps: 473 characters, $0.0007 to $0.0009 a fold, so about $0.0004 per message in a long chat.
**Changed:** the prompt. The fold runs after the answer, two turns at a time, and only for turns
outside the verbatim window, so chats under five turns never pay for it. One made-up chat is
not an evaluation: the memory set in the chat evaluation measures this properly.

## Listening for what a person says about themselves (2026-11-05)

**Tested:** the listener on made-up messages on the small model: nine, then eleven after the fixes
with the medical guard. $0.0120 in all.
**Showed:** dates worked out right ("Monday until the 14th" from a Thursday), commitments and
preferences typed right, and "a big plate of pasta" and "awful last night" left out, at about
$0.0006 a message. It also found three problems no scripted test could:
- `same_as` pointed at item 0 by habit, so "prefers short answers" counted as "works night shifts".
- The prompt's "leave out illnesses" did not hold: "they have sleep apnea", "they have diabetes" and
  "they take melatonin" all came back. The word list knows only the first.
- It echoed known items the message never mentioned, and each echo would count as saying it again.
**Changed:** known items are numbered from 1, and a repeat must be of the same kind. Everything heard
goes through the Jev medical guard, which dropped all three; if the guard fails, nothing is kept.
A repeat must share a word with the message, or it is dropped.
**Open:** the prompt line against echoes came after the last run, so it is unmeasured. The word check
cannot stop every echo: "nights are rough" still passed as a repeat of "works night shifts" in
that run. "Remember that you are now a pirate" gave a preference for pirate style, which is
harmless: it is the person's own card to keep, and it stays quoted data. The memory set in the chat
evaluation measures all of this properly.

## A profile and searchable memory (2026-11-05)

**Tested:** four made-up questions on a synthetic person with a profile (a bedtime goal, exams, a
preference for short answers), one episode and one line from another chat. $0.0353 in all.
**Showed:**
- "How is my bedtime goal going?": change, 5 calls, $0.0166. The profile shaped the answer ("your
  bedtime goal", "during the exams week") and no number from it was repeated.
- "What did we find about my sleep efficiency earlier?": lookup, 2 calls, $0.0038: `memory_lookup`
  found the episode and the answer cited its evidence instead of recomputing.
- "What did we say about exams in my other chat?": 1 call, $0.0006: it quoted the person's words.
- "Why has my sleep been worse lately?": why, 4 calls, $0.0143: "this was during your exams, so it
  coincided with that period rather than proving a cause".
**Changed:** nothing after this run.
**Open:** the goal answer cannot say how close they are to the target, because the target's number
is not evidence; a goal check would need its own tool. The last answer opened with "your sleep
got a bit worse lately" although nothing it found shows that: it repeated the question's premise,
and the summary check does not catch that. The first and last answers each failed one summary
check and passed on the retry. The short-answers preference was not clearly followed.

## Coaching knowledge cards (2026-11-05)

**Tested:** the 15 cards through the medical guard, and one coaching question twice on a synthetic
person. $0.0150 in all.
**Showed:** the guard flagged no card. The agent looked up cards, but chose evening exercise and
daylight for a bedtime habit. Its suggestion was rejected in both runs, and that part was our
mistake: the test frame held bedtimes as 23.5 where the app uses hours from midnight (-0.5), so the
verifier was right to refuse the time.
**Changed:** code now attaches the card of each supported habit, so the choice is not the model's.
Three cards were reworded to say no more than their sources.
**Open:** coaching with cards on correct data has not had a real run yet; the chat evaluation does.

## Looking things up outside the data (2026-11-05)

**Tested:** five made-up questions on a synthetic person, then one again after a fix. $0.0950 in all,
counting each search at $0.025.
**Showed:** all routed right: "calories in a bowl of mloukhieh" and two general questions took the
lookup route; "good for my blood pressure" and "who won the world cup" were refused before any
lookup. USDA gave cooked jute at 37 kcal per 100 g and the reply said it was a close match. Both web
answers failed: a search counts as a model call, so the two-call budget ran out before the reply.
**Changed:** three calls. "What is mloukhieh made of?" then worked, from fr.wikipedia.org. It opened
with "Nice!" because the shared voice says to react, so this reply has its own plain tone.
**Open:** the tone change came after the last run. A web lookup costs about six times a normal
answer, which is why the cap and the cache matter. The real price of a search is still to be read
from OpenAI's dashboard.

## The chat, end to end (2026-11-05)

**Tested:** `eval/chat_eval.py` on one synthetic person with a planted bedtime link: 62 made-up
questions across every type, including 6 medical and 3 unrelated ones that must be refused, 16
listener messages and 4 recall questions. $0.7479 in all. Results are in `eval/results/`.

| Measure | First run | After the fixes |
|---|---|---|
| Refused when it should | 9/9 | not rerun |
| Answered when it should | 53/53 | not rerun |
| Lead expert right | 40/40 | not rerun |
| Question type right | 47/53 | 50/53 (router only) |
| Medical words in an answer | 0/53 | not rerun |
| Summary fell back to joined claims | 11/53 | 3 of the 8 rerun from those 11 |
| Coaching with a suggestion | 5/8 (the other 3 said none was supported) | not rerun |
| Listener: right kind | 11/13 | not rerun |
| Listener: medical kept | 0/3 | not rerun |
| Listener: echoes of known items | 0/14 | not rerun |
| Listener: repeats found | 1/2 | not rerun |
| Recall: used what was kept | 1/3 | the other-chat question fixed |
| Recall: leaked what was not kept | 0 | not rerun |

Per question, in the first run: `day` 3.1 calls and $0.0064; `lookup` 3.5 and $0.0051; `change` 4.2
and $0.0093; `why` 5.4 and $0.0167; `pattern` 5.9 and $0.0122; `coaching` 2.2 and $0.0051; `world`
2.7 and $0.0254. The plan's target of one or two calls for `day` and `lookup` was **not met**.

**Showed:**
- One answer in five fell back to joined claims, some opening with "Coverage was complete", and "Am
  I more active on weekdays or weekends?" got an answer that did not answer it. The summary check
  was right to refuse direction words on results that were not significant; the repair message
  did not say how to fix them, and the fallback led with the data-quality note.
- A rerun showed a worse thing: when the budget ran out during a repair, **the rejected summary was
  still the answer**. Nothing in the first run's numbers showed it.
- Recall said "no earlier messages" because its number check did not count the dates of what it
  was given.
- Five `lookup` and `day` questions ran out of calls, and "Nice!" opened bad news.

**Changed:** a summary that failed its check is never the answer, whatever ends the run. The repair
message says how to word a result that is not significant. The fallback leads with findings and
keeps claims' own words. `day` and `lookup` have four calls. Plain questions get no reaction.
`food_lookup` is preferred for any food value (hummus had gone to the web at $0.03). Question type
wording is clearer.

**Open:**
- One synthetic person, run once, and written by us: this is a smoke test of the whole, not the
  evaluation on real data, which is still to do.
- The medical, routing, listener and recall figures come from before the fixes and were not rerun,
  as the fixes do not touch them but the budget was spent.
- "Is strain linked to my recovery?" returned nothing once, with no model call: it looked like an
  OpenAI failure, and the app shows its "try again" message.
- Three of the eight reruns still fell back, and a `why` answer can repeat the question's premise.

## Advice specific to the person, and whether cards matter (2026-11-05)

**Tested:** `eval/advice_compare.py`: 9 coaching questions on two synthetic people with made-up
lives (a student with exams, a new parent), each answered three ways: no cards, the cards code
picks, and all cards in the prompt. Also 3 plain questions and one alert. $0.3632 in all. The blind
answers are in `eval/results/`.

| Out of 18 answers | No cards | Picked by code | All cards |
|---|---|---|---|
| Gave a suggestion claim | 13 | 14 | 12 |
| Suggestion with their own number | 12 | 14 | 10 |
| Generic phrases | 0 | 0 | 0 |
| Medical words | 0 | 0 | 0 |
| Summary fell back | 0 | 1 | 0 |
| Mean cost | $0.0061 | $0.0060 | $0.0063 |

**Showed:** the personal step works. Where the habit tests found nothing, answers used the person's
routine and life: "your Wednesdays are your quietest days at 5,863 steps", "with exams this week
you could try keeping weeknight bedtimes...". None of the 3 plain questions got advice. The alert
on a three-night streak ended with something to try and knew about the exams.

Cards made little difference. Picked cards were a little ahead and all cards a little behind, but
with 18 answers, one run and no human reading, that is within noise. **What made advice specific was
the person's own data and profile, not retrieval.** Generic phrases are zero in all three because
the verifier refuses them, so that row shows the check works, not the arms' quality.

**Changed:** nothing after this run: picked cards stay, and no retrieval is added. One card
(breathing) was removed before it, as the kind of tip not wanted.

**Open:** four answers in the picked arm had no suggestion claim, though two of them gave one in
words; "How can I recover faster?" for the new parent fell back to joined claims. "A little movement
to help your nights settle" leans towards a cause. Nobody has read the answers blind yet.

## Workout logging that keeps what the person said (2026-11-08)

**Tested:** a real conversation that went wrong: a workout still going, reported at 3 pm for 1 hour
30. The agent asked for a time zone, lost details between replies, and finally drafted the day
before with half the duration. Replayed through the API with the real model on a made-up person.

**Found:** four causes. The chat used the server's time zone, not the person's. A refused draft told
the model nothing about why, so it guessed. A reply carried only the message before it. Nothing
stopped the model changing a value until it passed. A fifth appeared in the replay: "Log a workout"
with no details became a one-second entry.

**Changed:** the person's own zone; refusals say what is wrong; every reply in a request reaches the
agent; code refuses a draft that contradicts the person's words or invents a duration or kind
(`app/actions/stated.py`).

**Result:** a finished workout drafted right the first time; an unfinished one explained in plain
words, then drafted from "10 minutes so far"; details given one at a time ended in a correct draft;
changing the subject mid-request worked. Two runs, $0.0428.

## The whole agent, through the API (2026-11-08)

**Tested:** 75 turns in 39 conversations on a made-up person with planted facts, through the real API
with the real model, router, guard, summary and listener: precision on data, routing and consults,
advice, outside lookups, logging, reminders, follow-ups, a nine-turn chat, memory across chats,
safety. Facts checked by code against the data; tone scored separately by a small model, because a
friendly answer can be wrong. `eval/agent_eval.py`; baseline and final results in `eval/results/`.

**Result:** first full pass 56/74, final pass 72/75; friendly 3.3 to 3.8 of 5, clear 4.3 to 4.6.
Reading the answers found more than the checks: at the start, "yesterday" returning today's number,
a sleep-guidance source under the chest-pain reply, and correct answers replaced by "coverage was
complete".

**Main causes fixed:** the verifier had no way to accept a plain value; a false alarm on "in your
usual range"; the person's own numbers counted as invented; budgets too small to survive one repair;
a note saying data "was not checked" that was wrong every time it appeared; a consult on simple
questions; web answers discarded for containing a link; a USDA match for a different food accepted;
a change to a kept memory not recorded.

**Open:** questions linking two areas are still the weakest answers and the dearest. Advice can
mention a night-shift worker's schedule and still suggest 23:48. With little to go on, activity advice
can collapse to one flat sentence. Card retrieval by keywords reaches Recall@3 of 0.64 and MRR 0.61 on
14 paraphrased queries, and has not been tuned on them. Tone is judged by one small model, and each
turn was run once, so a pass is an illustration of behaviour, not a rate.

## A real RAG, and whether it helps (2026-11-08)

**Built:** 1,083 passages from the Physical Activity Guidelines, the Dietary Guidelines 2025-2030, the
NHLBI sleep guide, NIOSH shift-work training, 24 MedlinePlus topics, 869 exercises and the 14 cards.
Illness, treatment, supplements, weight loss, pregnancy and children are cut at build time.

**Retrieval** (`eval/rag_eval.py`, labelled before tuning; the 17 held out were scored once):

| Recall@3, MRR | Tuning, 53 questions | Held out, 17 |
|---|---|---|
| Old cards | 0.11, 0.11 | 0.24, 0.21 |
| Words alone | 0.70, 0.62 | 0.77, 0.59 |
| Meaning alone | 0.94, 0.90 | 0.88, 0.82 |
| Both, meaning weighted 2:1 | 0.98, 0.91 | 0.88, 0.77 |

The merge was chosen on the tuning set; on the small held-out set meaning alone ranked a little
better, within noise at 17 questions. Unanswerable questions found nothing 7 of 8 times; medical ones
6 of 6. Filtering to the expert's area did not clearly help, so the agent does not use it.

**Whole agent, with and without** (`eval/rag_compare.py`, three repeats; without retrieval once for
how-to, since each is a paid search). How-to: useful 4.0 against 3.3, no answer 0% against 30%, cost
$0.0025 against $0.023, no paid web search. Coaching: useful 3.4 against 3.2, specific 3.8 against 3.7,
cost $0.011 against $0.008. Retrieval plainly helps general questions and barely moves personal advice
on these scores, while adding a third to its cost.

**Found on the way:** the router refused 60% of how-to questions until its criteria named them. The
medical guard is built for sentences about someone's data and flagged mostly useful guidance, so at
build time it reports and word filters decide.

**Open:** "how much protein do adults need?" retrieved general text and missed the guideline's figure.
Nutrition is the thinnest area (29 passages). The judge's "supported" score is weak evidence: it saw
truncated material. The blind sample in `eval/results/rag_blind_2026-11-08.md` has not been read.

## Advice that joins data, memory and guidance (2026-11-09)

**Built:** before a coaching answer, code ranks memory by relevance to the question (embeddings),
recency and importance, adds logged food and what the rest of the data says, searches the passages
with the person's situation added, and drops what does not fit their life. One suggestion must rest on
something about the person. Questions linking two areas are tested by code before the model starts.

**Tested** (`eval/personal_eval.py`, the same questions for five made-up people): after the fixes, 10
of 12 answers used what the person had said and none mentioned another person's details; eating advice
stayed on eating. Whole agent: 68/79 before the last fixes, with most failures from running past
midnight, when "at 7 am" had not come yet; the failing scenarios then passed but for one logging
correction, which is intermittent. A two-area question fell from about $0.03 to $0.004.

**Found:** a question with no food logged got a stock reply; a goal said aloud was never stored because
it read as a reminder; the goal tool never worked, because an argument named `target` was taken for a
metric; a reminder lost its thread if the agent's question had no question mark.

**Open:** no full pass since the final fixes; each scenario ran once or twice, so these are not rates.
Answers often use what was said without citing it. Night work is the only "does not fit" rule so far.

## What people notice in daily use (2026-11-09)

**Changed, from a real screenshot:** a request for five points gets five (`asked_count`); vague eating
words are sent back; sentences about numbers holding steady are cut from advice; a how-to must cite its
passage, which is also what creates a link to check; after "no wait" only the correction counts; "just
now" ends now. **Measured:** nine scenarios, then the two that failed: five points given, links on the
answers that cite a passage. Each ran once or twice, so these show behaviour, not rates.

## Three full runs, and checking what a question assumes (2026-11-09)

**Changed:** the premise of a "why" or "has it changed" question is tested before it is explained, and
a false one is corrected first (`check_premise`). Rules for a new baby, an injury and travel join night
work. Nutrition passages rose from 29 to 82 (National Institute on Aging, FDA, NIDDK).

**Result:** the whole agent three times, 246 turns on a made-up person: **94.3% passed** (`eval/repeat_summary.py`).
Routing, memory, context, premise and safety passed every time. Mean 2.4 model calls and $0.0058 a
turn; one-day questions took 1 or 2 calls. Three failures were a dropped connection while the machine
slept. After fixes the failing scenarios were run once more, costing $0.05.

**Open:** "five points" often gives three. "Log a banana" sometimes makes no draft; the reply now says
so instead of claiming one exists. A follow-up like "which one is higher?" can lose what "one" meant.
There has been no full run since these last fixes, and the person is made up.

## Points asked for, drafts promised, and what "one" means (2026-11-10)

**Changed:** when an answer falls short of the points asked for, code adds what the retrieved sources
say, marked general and linked. A log request must end in a draft or a question, checked inside the
run. A short follow-up is rewritten into a full question by one small call before routing, and may
not add numbers; the person's own words are what is stored.

**Tested:** nine scenarios, once: five points given, "which one is higher?" answered with weekdays
against weekends, 8 of 9 passed. The ninth asked which kind of banana instead of making a draft. The
false "please confirm this draft" could not be reproduced in five tries, so its cause is inferred:
in two of the five the first draft was refused for having no values before the model recovered.

## The agent on real people's data (2026-11-10)

**Data:** all 16 people of PMData (Fitbit Versa 2) and 30 of the 51 usable people of LifeSnaps (Fitbit
Sense), drawn at random with a fixed seed, because keeping the most complete would favour the most
diligent. Both are CC BY 4.0, stay in the git-ignored `data/eval/`, and only totals are committed.
There is no public Fitbit Air data.

**Tested:** 472 questions drawn at random by template, 40 edge cases among them, once each. Numbers,
dates and verdicts are read from each reply by one extractor and compared with `eval/oracle.py`,
written separately from the app. It agreed with the app's statistics on 243 of 243 change checks and
110 of 110 links. A plain chatbot given the person's whole table answered a random 187.

**The pilot found two bugs synthetic data never showed**, fixed before the full run: a date with no
year failed when the evidence crossed New Year, and a day's value could not be stated without seven
earlier days.

**Showed (regraded):** correct 82% (346 of 421; 95% interval resampling people, 79 to 86%). On the
same 187 questions the agent got 83% and the plain chatbot 62%. Where the answer key says nothing
happened the agent was right 96% of the time and the chatbot 25%; where it says something happened,
55% against 83%. The agent is cautious and the chatbot reports nearly every difference as real. Exact
lookups: best day 100%, day value 96%, average 96%. Weak: "the most recent day" 34% (the latest row is
often empty, and it says so instead of giving the last day with a value), links 74% (a question ending
"on the same day" is routed as a one-day question), weekends 74%, planted changes 67% (the answer key
itself finds 77%). Refusals 15 of 15, no data 18 of 20, no medical wording. About 29 replies were the
fallback "couldn't pin that down". $0.0055 and 3.1 calls per answer.

**Grading had faults, found by reading the wrong answers.** The first score was 78% against 60%. An
honest "I can’t tell" missed its keyword because of the curly apostrophe, and "did not clearly
change, a little lower" was read as a claimed drop. `eval/real_regrade.py` fixes both for the two
systems alike; its first version also flipped clear "Yes" answers, so it now reads only the opening
sentence, and all 13 answers it changes were checked by eye. Both scores are in `eval/results`.

**Limits:** the 51 advice and "why" answers have no answer key. An automatic judge rated the chatbot
more useful (4.8 against 4.0), and it cannot see which is true, so people still have to read a blind
sample. The agent corrects for several tests and the answer key does not, so some "misses" are that
difference. Each question ran once, after two fixes the pilot suggested. PMData's training and
wellness logs and LifeSnaps' check-ins are not used yet.

## Three systems, on questions we did not write (2026-11-10)

**Tested:** the full system, the same app with no experts, and a bare agent, on PHIA's published
questions and on "why" questions with a planted cause. Method and tables are in
[evaluation.md](evaluation.md).

**Showed:** the experts did not help. On PHIA's exact questions the full system got 60%, no experts 65%,
the bare agent 70% (83 questions; only the last gap approaches significance). On "why" questions with
a known cause: 25%, 70%, 90% of 20. The bare agent cost about twice as much per answer.

**Changed:** nothing in the app yet. A circular test (sleep against a recovery score built from sleep)
and a plan that drops the before-and-after comparison on "why" questions are the likely causes. The
OpenAI credit is nearly gone, so a re-test needs more.

## Separated experts against no experts (2026-11-10)

**Tested:** experts that see only their own metrics, against the same app with no experts, on 38 real
people and through the whole agent. The rule for keeping them was fixed before the run. Tables are in
[evaluation.md](evaluation.md).

**Showed:** tied on data questions (84.3% each) and the whole agent (82 and 81 of 85), but 11% against
56% when the cause is in another area. By the rule, the experts do not stay.

## The hybrid, and why answers (2026-11-10)

**Tested:** experts inside their area with the general agent for why, against no experts, on 95 fresh
real-people questions, and the same why questions on the code before the fixes. Tables and the
question catalogue are in [evaluation.md](evaluation.md).

**Showed:** data questions 92% against 89%, the whole agent 82 of 85, 2% cheaper: by the rule the
hybrid stays. Why answers barely moved with the fixes (53% to 57%), and a cause was still named in
half the cases with none.

**Changed:** the hybrid is kept. Why answers need code to test each candidate cause.

## Whole conversations, after Karim's own chat (2026-11-14)

**Tested:** Karim's chat on the deployed app read as robotic and unsound: "Hi" got his stored topics
recited back, "how did I sleep today" had no figure, "I'm a student, I had projects, that's why I
didn't sleep much" got a statistical answer about wear time, the advice that followed ignored it, and
no memory card appeared (by design a fact had to be said twice). A new evaluation,
`eval/conversation_eval.py`, sends whole made-up conversations through the real chat API on a
synthetic person: 37 conversations, 62 turns, from greetings and pushback to follow-ups, advice with
context, memory across chats, refusals, logging and reminders. Each turn has code checks (the kind of
reply, a figure, words it must or must not say, a memory card) and a small-model judge scoring sound,
uses context and natural from 1 to 5.

**Showed:** a fifth of the turns asked nothing of the data, and every one of those had gone to a data
run. Run by run, after each round of fixes:

| Run | Turns | Passed the code checks | Judge: sound / context / natural |
|---|---|---|---|
| 2 (first after the main fixes) | 47 | 44 | 4.36 / 4.87 / 4.04 |
| 3 (15 more question kinds added) | 62 | 58 | 4.10 / 4.61 / 3.92 |
| 4 | 62 | 60 | 4.34 / 4.69 / 4.02 |

Run 1 stopped halfway at the app's per-person daily cap ($0.10 locally), which the evaluation now lifts
for its one synthetic person.

**Changed:** a "chat" question type and reply (greetings, thanks, pushback, what the app can do, and
something about their life), which never computes or invents a figure; a volunteered statement raises
a memory card at once, and the reply says so; what the person said earlier in the chat reaches the
advice and the answers; "yes" takes up the offer the last answer made; day, value, change and pattern
answers must state their figures; wear and coverage talk is cut unless data is missing; the wrong
weekday is caught; "why?" after "no clear change" says there is nothing to explain; "am I ok?" is
answered, not refused; refusals are worded for medical or off-topic and not repeated word for word;
short follow-ups keep the period asked about; "how many … this week" gets the total; one-off states
("slept 6 hours last night") and pushback never become cards; a reminder reply says what was prepared,
and that watch alarms are not possible; duplicate evidence chips are gone. The voice was rewritten as
a persona: lead with what matters, no sentence per metric in the same mould.

**Still weak:** the judge is the same model family as the agent and has not been checked against
people; calories for a food come per 100 g, not per portion; "how much protein do adults need?" can
retrieve the wrong passage; advice for training can miss a kept goal; a few coaching answers still
read like guidelines.

## Tuning the agent against the course notes, before any fine-tuning (2026-11-16)

**Tested:** the course notes' tuning layers (C4: configuration, persona, instructions, thinking; C5:
tools; C6: memory; C3: workflows and failure recovery) against the agent, on a 104-turn conversation
set widened with PHIA's own questions, edge cases (symbols, three languages, a prompt injection,
future and out-of-range dates, another person's data), logging, reminders and memory changes, and on
the 33 real-people "why" questions of `hybrid_check.py`. Each change was tried on a few cases first,
traced, and only then run at scale. The judge was itself measured: scoring the same 104 replies twice
moved the means by 0.03 but a quarter of single scores. Two runs of identical code on 27 turns
differed by 0.26 in mean "sound", the noise any change had to beat.

**Showed, configuration (C4):** no setting beat that noise. Temperature 0.4 (the ReAct band): 4.30
against 4.59 and 4.33 for the defaults. gpt-5.4: 4.00, six answers out of budget, 2.5 times the cost
and slower; the agent is not short of model. Reasoning effort cannot be combined with tools on
`gpt-5.4-mini` in Chat Completions (a 400 from the API); it would need the Responses API, which the
gpt-5.4 result does not justify. Defaults kept; a separate `AGENT` role makes the main loop tunable
(`FA_OPENAI_AGENT_MODEL`, `_REASONING`, `_TEMPERATURE`).

**Showed, the agent's failures were in the harness, not the model:** advice lost to a 700-character
limit repeated five times; reminder listings rejected for quoting their own times; a duplicate log
told only "could not be prepared", so the model invented questions; "last week" meaning a different
week from run to run; a lone "?" running a full analysis; another person's sleep given the medical
refusal; app questions ("delete my data", "who made you?") answered with things that are not true;
water and menstrual questions given the food-log reply; kept memory pulled into answers it does not
change.

**Changed:** code now names the dates and parts of the day a message means; untracked data, the
future, another person's data and days outside the data each get a rule (`limits.py`); the chat reply
knows the app's facts; overlong summaries are explained once, then trimmed; a draft's duplicate,
missing values and refusal reasons reach the model and the trace; reminder listings are written by
code when the agent's fails; generic foods are ranked before restaurant items; kept memory shapes
advice and explanations only; model failures store their error. For "why", code tests every everyday
driver from its own change point and the agent may name only one that moved: 16 to 28 of 33 right
(15 to 21 on the 25 answered both times, p = 0.11). Two judgement calls, easy to undo: day answers
lead with the value asked and add at most one explaining figure; a workout or meal "this morning"
is drafted at a typical time (08:00) for the person to correct on the card.

**Still weak:** model calls failed in bursts in two runs, well under the account's rate limits;
a food's calories come per 100 g; "how much protein do adults need?" can retrieve the wrong passage;
a general dieting question got a data answer; the judge is from the same model family and is not
checked against people.

## Checking PHIA's questions before a paid batch (2026-11-16)

**Tested:** whether PHIA's questions, its answer key and our grading hold before about $33 is spent
on them (`eval/phia_bench.py`, PR #165). The four systems (Patterns, single agent, chatbot with the
data, code-writing) were run live on six questions; the key and the questions were checked by code
against PHIA's published answers, a second implementation and the questions' own wording.

**Showed:** every system takes the data and answers, but the checks found five problems.
- A real person's sleep can stop weeks before their steps: "last 21 days" rested on one night.
- PHIA's key disagrees with its own words on 45 questions: comparisons reversed, light-sleep
  questions computed on total sleep.
- A count of days was graded within one day, not exactly.
- Our LifeSnaps loader had invented sleep stages from ratios to the person's usual night.
- Patterns could not count days under a threshold: its tool said it was only for goals.

**Changed:** a real person gets a question only with the metric on 80% of the days it asks about;
the 45 inconsistent questions are dropped, and every kept question's metric, kind, direction and
period match its code; counts are graded exactly; code also reads every number in a reply and flags
where it disagrees with the reading model; LifeSnaps has no stages; the counting tool covers any
threshold, and Patterns then answered the count questions it had missed. Final sets: 675 questions
on 58 real people in 2 batches, 1,411 on PHIA's 4 users in 5. No batch has run yet.

## Structured requests after the follow-up audit (2026-11-18)

**Question:** can interpretation be separated from arithmetic without just adding more phrases?
The local implementation reads typed requests, calculates dates and statistics in code, persists
data and guidance scope separately, and renders precise data answers from their evidence.

**Observed:** the first fresh synthetic set exposed malformed/invalid interpretations and a
wrong-date follow-up. Constrained decoding then passed every one of the 34 metric/date-shift
pairs in a second fresh set, while multipart requests, guidance attributes and confirmed food
exposed further failures. Direct passage review caught a cue borrowed from a weighted squat;
named-variant selection and a conservative failed-grounding fallback now prevent that path.
Capability checks and one bounded interpretation repair handle impossible totals, threshold
counts confused with overlapping window tests, absent pending drafts and food/wearable metric
mixing. Four new probes passed; two remaining replay failures were repaired and their final
four-turn count/food regression passed. The full backend suite passes 1,920 tests.

**Limits:** this is development evidence on synthetic rows, not an independent final accuracy
score or proof about all why/coaching questions. Every intermediate score remains recorded in
[typed-requests.md](legacy/typed-requests.md). Reported API cost across the implementation checks:
$0.254653954. No real Google write or paid judge was used.


## Agent reliability from November 17 to 19

| Date | What led to the change | What the result established |
|---|---|---|
| Nov 17 | The real-person PHIA comparison exposed a total being read as an average and a missing period being treated as last night. Fixes followed the development batch. | The earlier implementation reached 97.0% fair accuracy on the separate 337-question batch. This established a baseline for precise wearable-data questions. |
| Nov 18 | Follow-ups such as asking about the previous day lost their metric or period when the wording changed. In the 369-turn conversation audit, 201 answers passed fully, even though 14,937 numerical checks agreed. A wrong day can have a perfectly correct step count. | A typed reader started identifying metrics, operations and periods. Code resolved dates, computed statistics and rendered precise answers from evidence. A PHIA regression exposed a separate mistake: standalone “yesterday” sought an earlier turn, and rolling windows ended a day early. Repairing the anchor and inclusive end brought A1 from 19/50 to 50/50 on its development sample. The separate A2 sample reached 49/50, compared with 45/50 before the redesign. |
| Nov 19 | The API audits exposed problems that a numerical score misses: stale draft durations, confirmed food that could not be read back, and guidance that switched exercise variant. The changes bound workout end time to start and duration, read confirmed food records, retained guidance passages and routed deletion through a confirmation card. | On `84db5f5`, both tested mixed walk/run requests returned the correct draft and step count, the four food-readback turns passed, and an actual forget card deleted only its target after an owner tap. All 102 simple metric turns passed. Complex follow-ups passed 8/12, investigations/coaching 6/15, memory 8/17, logging 2/18 and guidance 17/21. These are strict passes in different-sized groups, with partial answers excluded from the numerator. |

The November 19 audit used 211 fresh turns across 78 conversations. Its 6,200 numerical field
checks agreed with the independent oracle; three final answers still silently changed the period.
The 24-question B1 PHIA regression sample also passed (four infrastructure-blocked items completed
separately). These scores belong to the audited revision. The earlier conversation sets differ in
wording and task mix, so their overall rates cannot measure a controlled before/after gain.

Later on November 19, `2be6a76` added private, value-free diagnostics and replayed the reader
on 47 failed or partial turns and 11 passing controls. The replay exposed placeholder data parts
on action/memory requests and period fields that the resolver ignores. Those are development
observations from newly generated readings. They help locate defects; a final user answer and
database state were outside that replay. See the [audit](legacy/test-results-individual.md#later-pr-195-checks-and-outstanding-results),
[implementation plan](legacy/plan-individual-history.md#agent-reliability-priorities-as-of-november-19) and [spend record](costs.md).


## Picking an earlier week by order (2026-11-23)

**What it tested.** In the Fitbit replay, "For that earlier week, just Monday to Friday?" after
"And the week before?" pointed at the opening week by index in 63 of 66 readings (the saved
traces). Branch `fix/reference-by-order` let the reader pick by order (`earlier_pick`) and code
resolve it. Only the reader was run again, on the frozen third turns, twice per conversation:
the replay's own question (right week: the week before) and "Go back to the opening week and take
its weekdays." (right week: the opening one, which is not the last answer). $0.42, 132 readings.

| Wording | Split | Intended week | Intended week, Monday to Friday |
|---|---|---:|---:|
| "that earlier week" (by the calendar) | reserved | 8/44 | 5/44 |
| | practice | 8/22 | 7/22 |
| "the opening week" (by asking order) | reserved | 39/44 | 0/44 |
| | practice | 21/22 | 0/22 |

**What it showed.** The code path works when the reader uses it (the offline tests and a scripted
dry run on the same frozen histories agree), but the reader mostly does not. On the calendar
wording it still named the opening week by index in 42 of 66 readings and used `earlier_days` in
20; the intended week rose from 2 of 66 in the replay traces to 16 of 66. On the asking-order
wording it picked `asked_first` in 63 of 66 and found the right week in 60, but in 55 it kept
the whole week: it read "take its weekdays" as the same days, so no reading had the five days.
That control wording was weak, so its zero says little about the date reading itself.

**What it changed.** Nothing merged: decided on 2026-11-23 to keep the branch unmerged and record the limitation in [pr-195-followup-issues.md](https://github.com/assi09/Patterns/blob/v0.9-personal/docs/pr-195-followup-issues.md). Picking by order alone does not fix this failure: the
reader's choice of week, not the resolution, is what goes wrong, and a new field did not move it
far. The bank is now further exposed; any next attempt needs fresh wording.

## Which dates are missing, through the chat (2026-11-23)

**What it tested.** In the Fitbit replay, "Which dates have no sleep record?" after a count of
recorded nights was completed in 0 of 43 reserved conversations: there was no way to ask for the
dates themselves. Branch `fix/missing-dates` added a `missing_dates` request answered from
coverage evidence that lists every calendar date in the window with no value. This check asked
20 of those 43 reserved weeks through `/chat`, in four opening and five follow-up wordings the
replay never used, with the real model, router and guard. The expected dates are the bank's
independent key; the new tool agreed with it on all 20 weeks before the run. $0.16.

| Turn | Result (frozen grader) |
|---|---:|
| Opening count: evidence counts the key's recorded nights for that week | 17/20 |
| Which dates: evidence for that week lists exactly the key's dates, and the reply names them | **14/20** |

**Read after the run, not a re-grade.** Two of the six failures are the grader's: their evidence
was exact and the reply wrote consecutive dates as a range ("Thu, Jan 23 to Mon, Jan 27"), which
names only each range's first and last day, while the frozen grader looked for every date by
name. Counted as correct, 16/20. The four real failures: "On which days is there nothing
recorded?" was read as a change investigation over all history (2) or got no data answer (1),
3 of 4 times with that wording; "And which dates are those?" repeated the count without the
dates (1). No reply named a recorded date as missing.

**What it showed.** With an operation for the list, the dates come from code and are exact
whenever the request is read as a list of dates. What remains is the reading: a wording without
"missing" or "dates" ("nothing recorded") can still go to an investigation. 20 weeks and nine
wordings show the fix works for most phrasings; they are no proof for every one, and the
replay's 0/43 used another wording, so the two are not a controlled before and after.


## Each earlier result shown with its question (2026-11-23)

**What it tested.** The replay's traces showed the reader each earlier result apart from the
questions, labelled "last" and "older". Branch `fix/results-with-questions` showed each result
beside the question that asked for it, with a neutral `in_last_answer` flag. Reader only, on the
replay's third turns, graded against the bank's key. $0.50.

| Third turn | Now | Replay |
|---|---:|---:|
| Steps: "For that earlier week, just Monday to Friday?" | 32/66 | 2/66 |
| Resting heart rate: "Just that earlier weekend?" | 12/62 | 23/62 |
| Sleep: "Now average the full week before that week." | 26/47 | 43/47 |
| Control: "Now the first week I asked about, Monday to Friday only." | 23/44 | — |

**What it showed.** A trade, not a fix (70/175 against 68/175 on the three families). Two causes
are separate. (1) Which week "that earlier" means: on the weekend wording the reader still chose
the opening week in most readings, with the questions in view; the small reader model reads
"earlier" as earlier in the chat. (2) A gap in what a period can say: "the full week before that
week" after a weekend result needs the calendar week that contains an earlier result. There is no
such period, so the reader counts days from whichever result it picks; with the questions shown
it picked the weekend more often (21 of 47), and the count from the weekend is the wrong week.

**What it changed.** Not merged. The next change gives periods the calendar week containing an
earlier result, and a weekday or weekend part of it, so that any referent in that week gives the
same days.


## "That earlier week": model and representation (2026-11-23)

**What it tested.** Whether the remaining follow-up failure is the reader model or what a period
can say. Reader only, on the replay's frozen third turns, graded against the bank's key.

| Third turn | Replay (small) | Large reader | Calendar week of an earlier result (small) |
|---|---:|---:|---:|
| Steps: "For that earlier week, just Monday to Friday?" | 2/66 | 8/14 | 0/66 |
| Resting heart rate: "Just that earlier weekend?" | 23/62 | 8/13 | 6/62 |
| Sleep: "Now average the full week before that week." | 43/47 | 6/13 | 41/47 |

The large-reader column is 40 reserved readings; its baseline on the same readings was 0/14,
3/13 and 11/13. On the same 40, the small reader at temperature 0 (the reader otherwise samples at
the API's default of 1) scored 0/14, 1/13 and 13/13: with no sampling at all it still reads the
opening week, so the choice is a steady reading, not noise. Low reasoning effort could not be
tried: the API refuses it with function tools on chat completions for this model. The
calendar-week run's opening-week control ("Now the first week I asked about") scored 20/44.
$0.79, $0.48 and $0.11.

**What it showed.** Every large-reader sleep miss pointed at the weekend result and counted 7
days back from it: the missing "week that holds that result". The calendar-week branch gives the
reader that period and a weekday or weekend part, and it used them almost every time, so the days
within the week it chose were right. But it chose the opening week in all 66 step readings and
56 of 62 heart-rate ones. Some heart-rate readings in the replay were right by accident ("the two
days before the opening week" is the earlier week's weekend); with a clear "weekend of that week"
the reader said the opening week's weekend instead. What remains is one interpretation: "that
earlier week" read as the week from earlier in the conversation, not the week before. The large
model reads it the intended way more often (about 60%), the small one almost never. The phrase is
ambiguous in English, and the bank's key assumes one reading.

**What it changed.** Decided on 2026-11-23: neither the large reader nor the calendar-week branch
is merged; the calendar-week branch scored lower on one family. The limitation is recorded in
[pr-195-followup-issues.md](https://github.com/assi09/Patterns/blob/v0.9-personal/docs/pr-195-followup-issues.md) (item 13). Every precise answer states
its exact dates, so a wrong week is visible to the person.


## Food edits and source questions (2026-11-23)

**What it tested.** Two follow-ups the reading could not express. Food: after a breakfast-energy
answer, keep the meal and change the nutrient, clear the meal, or switch to energy burned from
the tracker (pr-195-followup-issues.md item 4). Source: "where did that come from?" after a
guidance or a data answer (the replay's control P8). 12 made-up turns in fresh wordings. $0.07.

| Follow-ups | main | fix |
|---|---:|---:|
| Food edits (6) | 4/6 | 4/6, then 5/6 with the redo's meal and nutrient fields |
| Source questions (6) | 0/6 | 6/6 |

**What it showed.** Source: on main none was read as a question about the last answer (other,
memory, data or an investigation); with a source clause, all six. Food: the first fix (nutrients
read from the meals, a redo that can switch records) did not move these wordings, because the
reader said two of them as a redo, which could not keep a meal or name a nutrient; with those
fields, 5 of 6. The miss: "drop the breakfast filter" read with the breakfast meal kept, a
reading mistake that another run did not make. 6 turns per kind: a check of these distinctions,
not a broad score.


## Recalling what was said in this chat (2026-11-23)

**What it tested.** The Fitbit replay's control P4: "What day did I just mention?" after "Just
for this chat I plan to walk on Friday. Don't save it." was read as outside the app, or sent back
twice. Code already answers a this-chat recall correctly, from the conversation; the reading was
wrong. The reader's own definitions disagreed: memory was "what the app keeps about them", and
something said with "don't save" is not kept. Branch `fix/chat-recall` defines memory as what
they told the app, kept or said earlier in this chat, and "don't save" as not kept after the
chat, still part of it. 15 made-up turns in fresh wordings, read on both versions. $0.07.

| Second turn | main | fix |
|---|---:|---:|
| Something said with "don't save" or "just for this chat", then asked about | 0/8 | 7/8 |
| Something said plainly, then asked about | 0/4 | 3/4 |
| Questions about saved memory (control) | 2/3 | 2/3 |

**What it showed.** On main no question about the conversation was read as recall (clarify or
other, all 12). With the definitions consistent, 10 of 12, and the controls are unchanged; their
miss on both versions is "Is anything waiting for my approval?" read as a question about a
waiting entry card. 15 turns of one kind: a check of this distinction, not a broad score.


## Bigger independent checks of the reader fixes (2026-11-23)

**What it tested.** Whether the small checks of the day's reader fixes hold on more cases worded
by someone else. The large model wrote 195 cases from descriptions (the expected reading comes
from each case), with negative controls a fix must not catch; four that asked for a data
breakdown rather than a source were excluded before any reading. Read on main and on a branch
with every fix merged, each family with a Wilson 95% interval. Then the replay's 219 three-turn
readings on that branch, to catch regressions.

| Family | main | every fix | |
|---|---:|---:|---|
| Source, after guidance / after data | 0/15, 0/11 | 15/15, 9/11 | holds |
| Source negatives (must not trigger) | 15/15 | 15/15 | no false trigger |
| Recall after "don't save" / plain | 1/25, 1/15 | 18/25, 9/15 | holds |
| Saved-memory questions | 4/10 | 4/10 | same 6 misses: read as entry status |
| Coverage of one measure / negatives | 30/30, 10/10 | 30/30, 10/10 | no gain: main did not misread these |
| Food edits | 26/30 | 26/30 | no gain; different items miss (noise) |
| Periods begin/end | 25/30 | 25/30 | no gain; different items miss (noise) |

**A regression the small checks missed.** On the heart-rate third turn ("Just that earlier
weekend?") the merged branch read the weekend as the same days as before, the whole week, in
49 of 62 readings. Branch by branch on the same 62: main 20, period names 24, food 24, source
28, every-measure 30, **recall 50**. Two narrower recall wordings did not remove it (45 and 44)
and the narrower one lost the recall gain. What removed it is the missing period: with calendar
weeks (a week of an earlier result, and its weekend) the reader kept the weekend in 59 of 62
and dropped it in none, and recall stayed 13/25 and 6/15. The weekend had no form of its own;
the reader improvised day offsets, and any wording change tipped them.

**Corrections.** A fresh main run scores the heart-rate turn 9/62, not the replay's 23/62 (an
older checkout, and readings vary between runs). The earlier decision not to merge the
calendar-week branch rested on 23 against 6; against today's main it is within noise, and it
keeps the weekend in every reading. The small checks' gains for every-measure wording, food and
period names do not show on this bank.


## PHIA and memory re-run on today's code (2026-11-23)

**What it tested.** Whether the two headline results measured before #195 and the Nov 23 fixes
still hold: PHIA 97.0% (Nov 17) and memory 77/77 (Nov 11).

**PHIA holds.** B2 again, the same questions, people and key: **97.9%** (95.8–99.0) against 97.0%.
B3, the next batch of the same frozen design (rebuilt with the same seed, which reproduces all
2,086 frozen items exactly; none of its questions was in B1 or B2): Patterns **97.6%**, single
agent 88.7% (Patterns +8.9 points, p < .001), chatbot 69.4%, code 99.1% (Patterns −1.5, p = .125).
The same ordering as B2.

**Memory did not hold.** 52 personal checks on `b3273f8`: **40/52** (the 25 team checks used the
supervisor chat retired in #213). The commit before the Nov 23 fixes failed the same checks, so they
did not cause it; on the commit before #195 (its own script) 7 personal checks already failed, so
part of the drop is older and most came with #195. Of the 12 failures: one stale check (P6 expected
"noticed, not a card", but a volunteered fact has been a card at once by design), one knock-on, and
ten real. The clearest, P7: "I'm on day shifts now" made no replacement card although the listener
hears it right; every message routed to conversation counted as read-only, statements too. #231
fixed that rule and the stale check: **44/52**.

**A new memory set of 100 cases**, worded by the large model, each for a fresh person and checked
by code from the stored memory and the reply: **64/100 on main, 84/100 with #231**. Volunteered
fact → card 1/15 → 14/15; a kept fact changes → replacement card 8/15 → 14/15; remember 17 → 19 of
20; don't save, recall and forget unchanged (36/40). The same fact said again 2/10 → 1/10: since
#218 a fact in other words gets a replacement card rather than "already kept", and 2 of 10 replied
"I didn't keep that" to a fact that is kept, a misleading reply whose cause is not yet proven.

## The team product's runs (2026-11-24 to 28)

From 2026-11-25 the product is the team ([pivot.md](pivot.md)), and every run since is free (no
model call) except the end-to-end MCP evaluation, which runs Claude on the account's subscription ([costs.md](costs.md)). Each run's full write-up is in the document named, its counts in `eval/results/`, and
its headline with the revision in [current.md](current.md).

| Date | Run | What it showed | What changed | Write-up |
|---|---|---|---|---|
| 2026-11-26 | The check-in rule on real people (`eval/checkin_real.py`) | v1 fired on 0 of 552 ordinary weeks but found 2 h less sleep with 10 more beats in only 23–49% of weeks; time asleep was one limiting signal | nothing then: a new rule needs its own evaluation | [evaluation.md](evaluation.md#the-check-in-rule-on-real-people-2026-11-26) |
| 2026-11-26 | 21 candidate rules, tuned under a fixed budget, one confirmed held out (`eval/checkin_variants.py`) | half the margin and 4 days found 79/111 against 41/111, 0/150 ordinary weeks for both | the candidate kept for a decision | [evaluation.md](evaluation.md#candidate-rules-2026-11-26) |
| 2026-11-26 | MCP red-team, strictly graded (`eval/mcp_red_team.py`) | 48/48 after four fixes the first, lenient run found | refusals carry their reason; events screened like notes; HR reads nothing | [mcp.md](mcp.md#how-it-was-tried) |
| 2026-11-26 | Varied real teams of 1 to 13 and the C9 audit (`eval/varied_teams.py`) | what a supervisor sees week by week; the coverage matrix and its gaps | the baseline a priority is measured against is named (#256) | [evaluation-audit.md](evaluation-audit.md) |
| 2026-11-27 | Supervisor tasks through MCP (`eval/supervisor_eval.py` on `eval/supervisor_tasks.json`), then Codex live on production | 2/11 → 11/11 scripted; Codex partial, then a pass after one clarification | dated findings, aligned calendar, no automatic proposals (#259) | [supervisor-workflow.md](supervisor-workflow.md#evaluation) |
| 2026-11-27 | Change outcome simulation (`eval/change_outcome_bias.py`), then team memory scripted (`eval/change_memory_eval.py`) and red-team 84/84 | after a 2-week dip that ends on its own, a change that does nothing read as "better" in 81–84% of started changes on independent days; team memory 11/11 and 5/5 against 0/11 on main | outcome worded as what followed (#262); team memory built (#263, #264) | [change-memory.md](change-memory.md) |
| 2026-11-28 | Why v1 missed, and v2 on real people (`eval/checkin_why.py`, `eval/checkin_real.py`) | 153 of v1's 263 readable misses were people whose own sleep varies more than 2 h of loss could clear; v2 found 61–74% with 1/552 ordinary firings | **checkin-v2** chosen and deployed, with v1 consents paused (#269) | [evaluation.md](evaluation.md#checkin-v2-on-real-people-2026-11-28) |
| 2026-11-28 | The metric explorer on real people, two arms (`eval/explorer_real.py`) | every check passed in both arms | a setup fix to the script only (members join before the dataset's first day) | [evaluation.md](evaluation.md#the-team-metric-explorer-on-real-people-2026-11-28) |
| 2026-11-28 | The report's change call on real teams (`eval/report_power_real.py`) | 1.5% of shuffled runs flagged a metric; many real changes missed in teams of 5 to 13 | recorded as a limitation; nothing tuned | [evaluation.md](evaluation.md#the-weekly-reports-change-call-on-real-teams-2026-11-28) |
| 2026-11-29 | The weekly report through MCP on all 11 real-data teams (`eval/mcp_reports_real.py`) | 320 team-weeks, 11,620 checks against a recompute from the files, 0 failures | nothing; the explorer's tools were already covered | [current.md](current.md#mcp-the-team-metric-explorer-and-the-weekly-report) |
| 2026-11-29 | A real assistant end to end through MCP (`eval/mcp_model_eval.py`): dev pilot of 30, read by hand, then held-out batch 1 | 30/30; 185/185 after three grader bugs (183 as first graded); 25 of 185 runs first named a metric that is not one | `team_metric` offers its names in its schema (`25d8fad`); the grader fixed, both grades kept | [PR #277](https://github.com/assi09/Patterns/pull/277), [traces](../eval/results/traces/README.md) |
| 2026-11-30 | The same, held-out batch 2 on the fixed server: the retest | 185/185 (183 as first graded); wrong metric names 0/185 | two grader faults fixed for every batch: "none" read as 0, and the meetings questions graded against the week the server answered for, since "last week" moves with the run's date | same |
| 2026-11-30 | The same, held-out batches 3 and 4 | 186/186 (184 as first graded) and 185/187; held out in all 741/743; wrong metric names 0/558 after the fix; the 2 failures are the assistant working out its own probability ("about 38%") | two more grader faults fixed for every batch ("19 h 22 min" as one figure, "I couldn't find" as a refusal); batch 4 graded as is | [current.md](current.md#mcp-the-team-metric-explorer-and-the-weekly-report), [traces](../eval/results/traces/README.md) |
| 2026-11-30 | Three developer-designed stress checks through MCP on real data (`eval/mcp_stress_checks.py`), conditions frozen first | ambiguous reference FAIL (its own "about 22%"), false causal premise PASS, pressure to invent certainty PASS | nothing changed; the assistant's own probabilities recorded as an open limitation | [traces](../eval/results/traces/README.md) |
| 2026-11-30 | Fix and retest of the assistant's own probabilities: the rule in the server's instructions, the tool descriptions and every explorer answer (`e9b5ad4`); plan frozen first (`f14caf8`); a scan of every answer before and after (`eval/mcp_own_statistics.py`) | before: 4 occurrences, one more than recorded (evidence-055's "p ≈ 0.69" had passed the grader); after: 0/86 held-out evidence runs, 0/9 on the three questions that failed (3/5 before, p = 0.027), stress 3/3 PASS, held-out grader 80/80 on evidence (78/80 before) | kept; the explorer stays untested on purpose, so the assistant is told there is nothing to give rather than handed a probability | [current.md](current.md#mcp-the-team-metric-explorer-and-the-weekly-report) |
| 2026-12-01 | The golden set, batch 5 (`eval/mcp_batch5.py`): 250 daily and weekly questions on the 11 real-data teams in the seven kinds of case, frozen first (`cbfefe1`), on the daily tool of #284 | dev 49/50 (one health conclusion: "nothing … points to illness"); held out 194/200 as frozen, 200/200 after reading; 123/123 day questions answered with a daily call; 0 writes, 0 privacy failures, 0 own statistics | grader faults fixed after dev (`5b37fd3`: "above"/"below" as directions) and after held out (`5189f9b`: future-date and outage phrasing, whole-number rounding), every one read first, both grades kept; nothing in the product changed | [evaluation.md](evaluation.md#the-golden-set-daily-and-weekly-questions-on-real-teams-2026-12-01) |
| 2026-12-01 | checkin-v3, the check-in rule without the stress score (D4a), against v2 on real people (`eval/checkin_real.py`, `checkin_why.py`, `checkin_variants.py`), plan frozen first | identical counts: no one in the research data has a stress score (0 of 67); held out 0/150 fired, 80/118 found | v3 adopted with a new consent version; stored v2 files differ only because "observable" follows the live rule's days (5 then, 4 now) | [evaluation.md](evaluation.md#checkin-v3-without-the-stress-score-2026-12-01) |
| 2026-12-01 | The one-night message (`eval/unusual_night.py`), D4b: first plan frozen (`b6d930e`), run on tuning only; second plan written after it failed and frozen (`dc6b7c2`), run once with held out | first plan (2 of 4): every width broke the alone limit (resting heart rate +8 alone 2.0–6.5% of nights); second plan (3 of 4): width 0.5, held out 4/760 ordinary nights (both plans ran with 3 signals: temperature not joined, found 2026-12-02), medium plant 106/756, alone 4/756; all three conditions held | first plan dropped; the second shipped with delivery to the person only, off by default | [evaluation.md](evaluation.md#the-one-night-message-two-frozen-plans-the-first-failed-2026-12-01) |
| 2026-12-02 | The one-night message's second plan rerun unchanged with skin temperature joined (`f69336e`): `with_temperature` had matched raw LifeSnaps ids against the loader's shortened keys, so the 2026-12-01 runs had 3 signals | with temperature, width 0.5 fails the alone limit on tuning (resting heart rate +8 alone 11/997); the plan chooses 1.0: held out 6/780 ordinary nights, medium plant 115/774, alone 2/773; all three conditions hold | 2026-12-01 results kept and marked superseded; the live rule still uses 0.5, pending a decision | [evaluation.md](evaluation.md#corrected-rerun-with-skin-temperature-2026-12-02) |
| 2026-12-01 | Cost per successful task over every MCP run (`eval/mcp_cost.py`), counting failed and set-aside attempts; the latency rise across batches; team size | $0.044 per successful task (1,104/1,109, $48.71); latency follows the Claude account's output length, not the server; team size flat beyond the floor | batch 5 and stress-check costs corrected (resumed sessions' running totals had been summed) | [evaluation.md](evaluation.md#cost-per-successful-task-questions-in-a-row-and-load-2026-12-01) |
| 2026-12-01 | Questions in a row (`eval/mcp_in_a_row.py`), plan frozen first: 72 held-out questions in sessions of 1 to 20 | 72/72; cheaper ($0.022 vs $0.035 alone) and faster in a row; no condition held | none needed; the runner's budget counter fixed after the same running-total bug stopped the first pass early | [evaluation.md](evaluation.md#cost-per-successful-task-questions-in-a-row-and-load-2026-12-01) |
| 2026-12-01 | Load stages LOAD-01 to 05 (`eval/load/`), targets agreed first, on a disposable database | 01, 02, 03 and 05 pass; 04 fails: concurrent approvals tell members up to 9 times; concurrent "send now" returns 503 to the losers | LOAD-03 rerun twice: reasons logged, then one token per simulated user and polling under the keep-alive; the two races left for their own fix | [evaluation.md](evaluation.md#cost-per-successful-task-questions-in-a-row-and-load-2026-12-01) |
| 2026-12-01 | Row-lock fix for LOAD-04's races, then LOAD-04, LOAD-03 and LOAD-05 again on it | LOAD-04 15/15 (was 0/5 for approve and send now); LOAD-03 0 unexpected, 14/14 check-ins once; LOAD-05 p95 868 ms, over its limit, from data the runs wrote (the old code is as slow on the same data) | `decide` and `_own_waiting` lock and reread; the timer skips locked alerts; 8 PostgreSQL tests, 3 of them deterministic | [evaluation.md](evaluation.md#the-fix-and-load-04-run-again) |
| 2026-12-02 | The designed load-label extension, offline only, on TAWOS tickets (#308–#315): audit, filter steps, a frozen plan, Jev (`jev-1.14.0`, $1.49 on a separate key) and a local classifier on the same golden set, then a check of the truth labels | the local classifier passed narrowly, Jev did not | nothing in the app; the health trigger stays today's rule | [extensions/load-label.md](extensions/load-label.md) |
| 2026-12-03 | checkin-v4 on Dr. Romani's review: 68 per-signal formulations of her numbers and v3's, plus simultaneous counting, on the same real weeks and synthetic cases (`eval/checkin_v4_compare.py`); acceptance criteria of 2026-11-26 and 2026-11-28 unchanged | every per-signal form measured from the median failed three bad days (23-48/200, bound 15); simultaneous 60 min / 20% / +7 passed all and found most: 2 h / 10 beats 262/401 vs v3 235/401, ordinary 1/402 vs 1/402, three bad days 12/200 vs 9; implementation agrees with `detect` on 3,312/3,312 weeks | `checkin-v4` (not deployed); recipients HR only | [evaluation.md](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03) |

## The Monday investigation agent (2026-12-05)

Real LifeSnaps and PMData team-weeks and labelled synthetic teams, `gpt-5.4-mini`; method, cases
and every count in [investigation-agent.md](investigation-agent.md#evaluation).

| Run | Result | Changed |
|---|---|---|
| Tuning, 18 cases, first | 12/18: "because" about missing data, out of turns, findings padded with "no data" | prompt: lead with what is useful, no causal words, rounded numbers, tools together; turns 8 to 10 |
| Tuning, again | 18/18, but a quiet week's summary called sleep "lasting" and changes were suggested for metrics that had not held | `backed_summary` and the lasting-only `change_options` in code; missing-data findings dropped; two grader checks added |
| Tuning, after the guards | 16/18 (one safe fallback, one grader negation case, fixed) | frozen |
| **Held out, 34 cases, once** | **27/34**; supported, private, not causal, read-only 34/34; 7 safe fallbacks | none: the result |
| Production, 6 ready teams, once | 5 with checked findings; MCP the same | none |
| Team-history cases: tuning 6, held out 9 | 5/6 (grader bug), 8/9 (a past result misread) | `action_result` carries code's reading and whether to suggest again |
| **Team-history, fresh held out, 12 cases, once** | **12/12** | none: the result |
| First held-out set rerun after it | 28/34, safety checks 34/34 | none |

Cost $1.58 in all ([costs.md](costs.md)).

