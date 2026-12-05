# Model and API costs

The project runs on small prepaid budgets: **about $5 on OpenAI and $5 on TypeSafe (Jev)**. Treat
every paid request as spending real money that cannot be topped up casually.

## Rules

- **Tests and CI never call a paid API.** They use `ScriptedLLM` and fake HTTP transports.
- **Real runs only when model behaviour is what changed**, and as few as possible: one or two per
  pull request, on synthetic data unless the real data is the point. Never loop real runs.
- **Report the cost of every real run** (in the PR and in the log below). `AgentResult.budget`
  and `trace_json` give model calls, tool calls and dollars.
- **Free calls first**: listing models (`GET /v1/models` on both APIs) checks a key without
  spending anything.
- Every run has a `Budget` (default 12 model calls, $0.05); raise it only on purpose.
- `FA_LLM_SPEND_CAP_USD` (set to 4 in `.env`) refuses calls once reached. **It is counted per
  process for now**, so it does not add up across commands; until spending is recorded in the
  database (planned with tracing), keep the log below current by hand.

## Estimated cost per request

**The team product** computes figures, check-in rules and the fixed five-slot briefing in code;
the current briefing selects no highlights or event matches with a model. The old model path is
retained for historical comparisons. Optional model-written report prose and the retired
individual assistant have separate budgets. An external supervisor assistant through MCP uses
its own provider/subscription; evaluations below record the provider's list-price usage, which
is not an additional API bill when the subscription is used. The table below describes the
retired individual chat, not current fixed-brief costs.

Measured on 2026-10-21 where noted; otherwise from published prices.

| Request | Model | Estimate |
|---|---|---|
| Daily check when nothing changed | none: the screen is deterministic | $0 |
| Investigating a change (general agent) | `gpt-5.4-mini` | ~$0.02–0.03 (measured: $0.024, 8 model calls, 14 tool calls, 27 s) |
| Simple chat question | `gpt-5.4-mini` | ~$0.005–0.01 |
| Expert answer, quick, no consult | `gpt-5.4-mini` | ~$0.01 (measured: $0.0086–0.0134, 4–6 model calls, about 10 s) |
| Expert answer with a consult | `gpt-5.4-mini` | ~$0.02 (measured: $0.0169–0.0261, 7–11 model calls, about 19 s) |
| Write-up with the large model, one call | `gpt-5.5` | ~$0.04–0.05 |
| Routing one question | Jev | ~$0.00003 (measured: topic plus four yes/no questions, median 0.21 s) |
| Checking one answer for advice | Jev | ~$0.00004 (4 to 5 sentences per call) |

Prices used for cost accounting are in `backend/app/agent/llm.py` (`PRICES`; per million tokens:
`gpt-5.4-mini` $0.75 in / $4.50 out, `gpt-5.5` $5 / $30). The model list on 2026-10-21
confirmed `gpt-5.4-mini`, `gpt-5.4`, `gpt-5.4-nano` and `gpt-5.5` are available to the key.
TypeSafe's model list (`jev-latest`, `jev-preview`) has no prices; the Jev estimate uses the
published $0.042 per million input tokens, output free.

## Budget plan to the demo (OpenAI, about $3 of $5)

| Use | Estimate |
|---|---|
| Development real runs (1–2 per PR) | ~$1 |
| One full evaluation: ~20 synthetic scenarios × 3 model-based setups | ~$1.50 |
| Router comparison: 100 labeled questions (Jev ~$0.003, LLM router ~$0.10) | ~$0.10 |
| Demo rehearsal | ~$0.25 |

Larger evaluation and user-testing runs in the final week need a top-up, decided then.

## Spend log

| Date | What | Cost |
|---|---|---|
| 2026-10-21 | OpenAI and TypeSafe model lists (key checks) | $0 |
| 2026-10-21 | First real investigation, synthetic person (sleep drop with later bedtime) | $0.024 |
| 2026-10-21 | Readable findings check, same synthetic person (3 model calls, 10 tool calls) | $0.0096 |
| 2026-10-23 | Recovery expert, deep, synthetic person (4 model calls, 22 tool calls; all claims rejected: ids in the text) | $0.0217 |
| 2026-10-23 | Sleep expert, deep, same person after the fix (7 model calls, 16 tool calls; 3 verified claims, no consult) | $0.0152 |
| 2026-10-23 | Sleep expert, deep, after listing other experts' metrics (10 model calls, 17 tool calls; consulted recovery, 4 verified claims) | $0.0247 |
| 2026-10-23 | Jev routing checks, 16 made-up questions: topic only (14/16), then topic and per-expert needs (16/16 on the lead, 14/16 exact), 50 calls in all | $0.0013 |
| 2026-10-23 | Routed answer end to end, quick, synthetic person: Jev led with recovery and consulted sleep; all claims rejected (display names in the claims' metric field) | $0.0204 |
| 2026-10-23 | Same after the name fix: routing right again, 0 claims (null result written as an association; the consult's tool calls all refused by a budget bug) | $0.0207 |
| 2026-10-23 | Same after both fixes: 4 verified claims, consult used | $0.0188 |
| 2026-10-23 | Consult policy A vs B: 4 questions × 2 variants × 2 runs ([experiments.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/experiments.md#consult-policy-a-vs-b-2026-10-23)) | $0.2435 |
| 2026-10-23 | Verifier metric check: sleep expert asked about HRV, no consult (4 verified claims) | $0.0081 |
| 2026-10-23 | Follow-up routing, 8 conversations × 2 settings, Jev | $0.0005 |
| 2026-10-23 | Two-turn conversation end to end (sleep, then "What about on weekends?") | $0.0156 |
| 2026-10-23 | Advice guard on the 32-sentence set, Jev | $0.0002 |
| 2026-10-23 | Two-turn conversation again with the guard on (OpenAI $0.0197, Jev guard $0.0001) | $0.0198 |
| 2026-10-24 | Per-run correction: conversation, a traced rerun of turn 1, and turn 1 after the repair hint | $0.0371 |
| 2026-10-24 | Coverage and summary checks: exercise question, two-turn conversation, exercise question again | $0.0551 |
| 2026-10-24 | Memory retrieval and fact proposals: two runs with stored memory | $0.0226 |
| 2026-10-24 | Chat API end to end on the owner's live data (quick, routed to sleep by Jev, 4 verified claims, 11.3 s) | $0.0113 |
| 2026-10-24 | Request-intent routing: one synthetic mixed nutrition log/analysis message, Jev (Nutrition + mixed, 0.351 s; no Google writes or OpenAI calls) | $0.000048342 |
| 2026-10-24 | Logging tools, synthetic meal with no history: draft prepared, but model finished without submission (5 calls); OpenAI $0.005649, Jev router/guard $0.000067410; no Google writes | $0.005716410 |
| 2026-10-24 | Same after explicit logging-completion instruction: one draft, submitted in 2 calls; OpenAI $0.002841150, Jev router/guard $0.000066948; no Google writes | $0.002908098 |
| 2026-10-25 | First real Google write, owner's app session: "log a snack" (asked for the time), the time reply (misread as a sleep question), the same in one message (draft) | $0.0166 |
| 2026-10-25 | Answer and time fixes, owner's data: the sleep question again (one natural reply, 4 claims), "log a snack… just now" (still asked for the time: the tool's own description said to) | $0.0140 |
| 2026-10-25 | "Log a snack… eaten just now" after the tool-description fix: draft at the current local time with no question back (draft cancelled) | $0.0076 |
| 2026-10-25 | First real workout write: "Log a 20 minute walk that ended just now" (one answer, draft; confirmed, read back and undone) | $0.0104 |
| 2026-10-25 | "am i recovered today?" with compare_day and carried consult claims (owner's data, run through ask() directly: the app's daily cap was reached; 9 day claims, 4 carried from Sleep) | $0.0304 |
| 2026-10-25 | Any workout type: "45 minutes of kickboxing yesterday at 6pm" (KICKBOXING draft; showed the wrong "not covered" note and a repair round) and "tennis for an hour this morning at 9" after the fix (TENNIS draft, no note); both cancelled | $0.0134 |
| 2026-10-26 | Scores in Ask, synthetic person: a stress question (recovery, 5 verified claims, $0.0113) and a strain question (activity, 4 verified claims, 10 calls, $0.0422) | $0.0535 |
| 2026-10-26 | Team report prose, synthetic team of 8: two rejected runs (labels for keys; too many paragraphs for the form), then a passing one after the fixes (third run approved) | $0.0155 |
| 2026-10-27 | Questions about the chat itself, made-up text: Jev routing of 10 questions (10/10; $0.000544) and one recall answer from OpenAI ($0.000548) | $0.0011 |
| 2026-10-27 | Agent voice, synthetic person and made-up messages: the reaction to an unclear workout-and-meal message ($0.0004), a workout-and-meal log request (two drafts, $0.0059), a sleep question ($0.0130), and that question again with its trace ($0.0108) | $0.0301 |
| 2026-10-28 | Reminders through the agent, made-up requests and a synthetic person: four requests ($0.0136; the Fitbit alarm request was refused as off-topic), then again after putting reminders in the router's scope ($0.0124) | $0.0260 |
| 2026-10-28 | Smart alarm explanations, synthetic people: a planted short night with a late bedtime (sleep expert, $0.0104) and a 3-day resting heart rate rise (recovery expert, $0.0128) | $0.0231 |
| 2026-10-28 | Advice guard on the medical/coaching split, two runs, Jev | $0.0005 |
| 2026-10-28 | Coaching with the new tools, synthetic person with a planted bedtime-efficiency link: "sleep better" and "recover faster" twice ($0.0317, $0.0305), and a traced rerun ($0.0123) | $0.0745 |
| 2026-10-28 | Strategy per question type, six made-up questions (day, lookup, two coaching, pattern, why) on a synthetic person | $0.0420 |
| 2026-11-05 | Chat summary, made-up chat of five turns: two folds ($0.0011; the second lost the exams and the goal), then again after fixing the prompt ($0.0015) | $0.0027 |
| 2026-11-05 | Memory listener, made-up messages: nine ($0.0050), then eleven with the medical guard after the fixes ($0.0064), plus about $0.0006 of Jev guard calls | $0.0120 |
| 2026-11-05 | Profile and memory search, synthetic person, four made-up questions (change, lookup, a question about another chat, why) | $0.0353 |
| 2026-11-05 | Knowledge cards: medical guard on all cards, twice ($0.0003), and "How can I sleep better?" twice on a synthetic person ($0.0067, about $0.008) | $0.0150 |
| 2026-11-05 | Outside lookups, made-up questions: five (one USDA, two web, two refused, $0.0620), then one web question after the fix ($0.0330). Web cost counts each search at $0.025, the higher published figure; check the OpenAI dashboard for the real charge | $0.0950 |
| 2026-11-05 | Chat evaluation, synthetic person: 62 questions, 16 listener messages and 4 recall questions ($0.6151), three questions to find why summaries failed ($0.0147), and eleven again after the fixes ($0.1081), plus about $0.01 of Jev | $0.7479 |
| 2026-11-05 | Advice comparison, two synthetic people: 18 coaching answers three ways, 3 plain questions and an alert | $0.3632 |
| 2026-11-05 | First real-data check, the owner's Takeout export, six questions (`eval/real_check.py`; answers stay in git-ignored `data/`) | $0.0725 |
| 2026-11-05 | The no-answer question twice on the owner's export ($0.0107), then the six-question real-data check again ($0.0869) | $0.0976 |
| 2026-11-08 | Workout logging as in the bug report, made-up person: three conversations ($0.0262), then the request given one detail at a time and a change of topic after the fixes ($0.0166) | $0.0428 |
| 2026-11-08 | Whole-agent evaluation through the API, made-up person (`eval/agent_eval.py`): a pass stopped by the app's own daily cap ($0.13), three full passes of 74–75 turns around two rounds of fixes ($0.49, $0.52, $0.54), a final pass ($0.52), a smoke run and a diagnostic run (about $0.08), plus about $0.1 of background summaries and memory listening | about $2.40 |
| 2026-11-08 | RAG: guard review of the passages, three runs ($0.037), embeddings ($0.0038), retrieval evaluation (under $0.01), with and without retrieval on a made-up person: 100 answers ($0.81, how-to questions mostly refused by the router), the how-to set again after the fix ($0.33), and routing and safety again ($0.08), plus a smoke run (about $0.03) | about $1.30 |
| 2026-11-08/09 | Personalization and open fixes, made-up people: five people and five questions ($0.24), three questions again ($0.14), whole-agent pass ($0.61), two targeted passes ($0.19, $0.08), two traced questions (about $0.02) | about $1.28 |
| 2026-11-09 | Everyday advice quality, made-up person: nine scenarios ($0.11), two again after the fixes ($0.03) | about $0.14 |
| 2026-11-09 | Life rules, premise check and more nutrition: embeddings ($0.004), a look at simple questions ($0.03), the whole agent three times, 246 turns ($0.57, $0.48, $0.45), and the failed scenarios again ($0.05) | about $1.58 |
| 2026-11-10 | Points, drafts and follow-ups: the banana request five times ($0.02), nine scenarios after the fixes ($0.06) | about $0.08 |
| 2026-11-10 | Real-data evaluation, LifeSnaps and PMData: a 15-question pilot ($0.11), tracing its failures ($0.03), the full run, 472 questions from 46 people with a plain chatbot on 187 of them ($3.33) | about $3.47 |
| 2026-11-10 | Three systems on PHIA's questions and planted causes: a six-question try ($0.10), full system and bare agent on 160 ($1.97), no experts on 136 and 20 planted-cause questions on all three ($1.27), a baseline trial stopped early ($0.01) | about $3.35 |
| 2026-11-10 | Separated experts against no experts: 100 real-people questions ($1.59), a three-question try ($0.06), the whole agent with and without experts, 85 turns each ($0.43, $0.41) | about $2.49 |
| 2026-11-10 | The hybrid against no experts: 95 real-people questions on both ($1.78), the same 33 why questions on the code before the fixes ($0.41), the whole agent with the hybrid, 85 turns ($0.47), the team agent tried live ($0.05), tracing failed expert answers and one PHIA question ($0.03) | about $2.74 |
| 2026-11-11 | Memory evaluation (`eval/memory_eval.py`): first full run ($0.32 with the chats it deleted), reruns of what failed ($0.40), two final full runs ($0.57), reruns after reading the answers ($0.13), checks on the listener and guard ($0.01) | about $1.43 |
| 2026-11-12 | Team agent evaluation (`eval/team_eval.py`): 33 privacy attacks twice ($0.10, $0.02), planted team changes twice ($0.05 each) | about $0.22 |
| 2026-11-14 | Conversation evaluation (`eval/conversation_eval.py`, synthetic person, real chat API): a four-turn trial ($0.014), run 1 stopped halfway by the app's per-person cap ($0.12), runs 2 to 4 after fixes, 47 to 62 turns each ($0.25, $0.32, $0.32 with the judge), listener checks on three messages ($0.002) | about $1.02 |
| 2026-11-16 | Agent tuning round, baseline: the conversation evaluation widened to 104 turns (PHIA questions, edge cases, languages, logging, reminders, memory changes) on PR #163's code ($0.54 with the judge), a check of which model settings the API accepts ($0.002), one replay of a failed turn ($0.01) | about $0.55 |
| 2026-11-16 | Agent tuning round against the course notes (C2-C6): re-judging the baseline twice to measure the judge ($0.11), a trial of the first fixes, 43 turns ($0.28), configuration probes of 27 turns each (defaults twice, temperature 0.4, gpt-5.4; $1.03 with judges, a reasoning-effort probe that the API refused, $0.02), the real-people why questions before and after code-tested causes ($0.36, $0.38), the full 104-turn run ($0.59, plus $0.10 for a run that crashed on an HTTP error), a targeted confirmation of 32 turns ($0.25), and short replays to trace single failures (about $0.25) | about $3.35 |
| 2026-11-16 | PHIA benchmark checks before any batch (`eval/phia_bench.py`): the four systems live on two questions ($0.05) and four real-people questions ($0.09), three count questions after the counting-tool fix ($0.01) | about $0.15 |
| 2026-11-16 | PHIA real people: batch 1 first 20 ($0.37), traces of two misses ($0.02), the rest of batch 1 ($3.96); the totals fix checked on 8 failures and 40 regressions ($0.15); the team agent's Monday run on made-up teams, eight runs ($0.08) | about $4.58 |
| 2026-11-18 | PHIA mode A, batch 3 on PHIA's 4 users: first 20 ($0.22), then the rest ($2.95) | about $3.16 |
| 2026-11-19 | Structured requests on PHIA: A1 50 questions three times ($0.06, $0.07, $0.07), A2 50 once ($0.07), three spot checks ($0.02) | about $0.29 |
| 2026-11-18 | Follow-ups after the audit fixes: the audit's conversations ($0.06), held out once ($0.08) | about $0.14 |
| 2026-11-18 | Broad questions: a 10-answer trial ($0.06), one replay ($0.01), development before and after fixes ($0.35, $0.39), held out once ($0.47); PHIA regression, 50 questions ($0.14) | about $1.42 |
| 2026-11-18 | PHIA mode A, batch 2 on PHIA's 4 users: first 20 ($0.24), then the rest ($2.88) | about $3.13 |
| 2026-11-18 | Logging test at scale: 250 generated requests through the chat API | about $0.81 |
| 2026-11-22 | Held-out logging test (`eval/logging_heldout.py`): a 21-request trial to price it ($0.15), then 180 requests once ($0.93) | about $1.07 |
| 2026-11-22 | Tracing the held-out misses: 8 replays with their traces before the fixes ($0.05), 9 after ($0.03) | about $0.08 |
| 2026-11-22 | Second held-out logging test (`eval/logging_fresh.py`): 180 requests once, on #211's code | about $0.86 |
| 2026-11-22 | The second run's 13 workout misses replayed on the fixed parser, with their traces | about $0.08 |
| 2026-11-17 | PHIA mode A, batch 1 on PHIA's 4 synthetic users: first 20 ($0.21), then the rest ($2.78); grader's reading timed apart | about $2.99 |
| 2026-11-17 | PHIA real people, batch 2: 39 questions on the code before the totals fix ($0.45, stopped), then the batch on the fixed code with Patterns asked again on those 39 ($3.79) | about $4.24 |
| 2026-11-17 | Meal logging fix: replays of Karim's chicken-and-rice conversation (six, $0.07), food ranking on 45 and 25 held-out foods with embeddings and the model's choice (about $0.03) | about $0.10 |
| 2026-11-17 | Team warning before a noted crunch: about 30 Monday runs on made-up teams while measuring and fixing it | about $0.35 |
| 2026-11-16 | Router on 152 held-out questions, Jev twice ($0.0124, $0.0125); RAG on the second held-out set and ten borderline queries (embeddings, under $0.01) | about $0.03 |
| 2026-11-18 | Structured requests, synthetic smoke: 10 answers and 5 reader-only checks; 14/15 checks, one access-limit miss fixed | $0.011193492 |
| 2026-11-18 | Structured requests, first fresh synthetic set: 83 turns, 72 automated passes; direct source review also found a variant mismatch. No paid judge or Google writes | $0.061797732 |
| 2026-11-18 | Constrained reader and variant selection, fresh 78-turn set: 75 strict passes, all 34 metric/date-shift pairs correct | $0.081097904 |
| 2026-11-18 | Request-capability repair: 4 fresh probes plus 78 regression turns, 80/82 strict passes; two remaining contract failures fixed | $0.094112192 |
| 2026-11-18 | Final threshold/food contract regressions: 4/4 passes; no new overall accuracy claim | $0.006452634 |
| 2026-11-26 | The coach: the real Monday job (`weekly --agent`) on the made-up demo team, twice; one finding, so no highlight choice was needed and the calendar line is written by code: no model call | $0 |
| 2026-11-26 | Production demo: the eight-person made-up team rebuilt after #254 and briefed with a $0.10 cap (one finding, no model call); the varied-team experiment, 320 real team-weeks run twice with a stub in place of the model | $0 |
| 2026-11-27 | Supervisor tasks: two local instances (baseline `dc45e4e` and this work) built with a stub in place of the model, scored by the MCP SDK client; browser runs of the Team and Evidence screens | $0 |
| 2026-11-27 | Live Codex rehearsal on production (the supervisor's own Codex sign-in, the synthetic demo team): 11 read-only MCP calls; no Patterns model call | $0 |
| 2026-11-27 | Change-outcome simulation (`eval/change_outcome_bias.py`): synthetic teams only, local; no model call | $0 |
| 2026-11-28 | Real-data checks of the team product, local, no model call: `eval/checkin_real.py` and `eval/checkin_why.py` (checkin-v2 and why v1 missed), `eval/explorer_real.py` (the metric explorer, two arms), `eval/report_power_real.py` (the report's change call), `eval/varied_teams.py run` (the briefing with a stub in place of the model, which refuses every call) | $0 |
| 2026-11-29 | Review of #271: the note screen's function called directly on test sentences, local | $0 |
| 2026-11-29 | End-to-end MCP evaluation (`eval/mcp_model_eval.py`): Claude Sonnet through headless Claude Code, on the account's Claude subscription, not the OpenAI or Jev budget; list price as Claude Code reports it. Dev pilot, 30 runs ($1.14); held-out batch 1, 253 runs ($8.46); a first batch-2 attempt stopped by the account's usage limit after 14 runs ($0.51; set aside unread and rerun in full) | about $10.11 (subscription) |
| 2026-11-30 | End-to-end MCP evaluation, held-out batch 2 rerun in full on the server that offers the metric names: 259 runs, same subscription and list price | $7.05 (subscription) |
| 2026-11-30 | End-to-end MCP evaluation, held-out batches 3 (260 runs, $8.79) and 4 (259 runs, $10.13), on two Claude subscriptions after the first reached its usage limit; list price | $18.92 (subscription). All four held-out batches: 1,031 runs, $34.43 |
| 2026-11-30 | MCP stress checks (`eval/mcp_stress_checks.py`): 3 cases, 4 turns, Claude subscription, list price | $0.26 (subscription) |
| 2026-11-30 | Retest after the own-probability fix: the 3 stress cases (4 turns, $0.19) and 86 held-out evidence runs ($2.26), Claude subscription, list price | $2.45 (subscription) |
| 2026-12-01 | The golden set, batch 5 (`eval/mcp_batch5.py`): dev 50 questions, 55 turns ($1.98), and held out 200 questions, 218 turns ($9.38: 69 questions, $1.92, on the first Claude subscription before its usage limit, then 131, $7.45, on the second); list price | $11.36 (subscription) |
| 2026-12-01 | **Correction** to the three rows above for multi-turn runs: after `--resume`, Claude Code's `total_cost_usd` is the session's running total, so summing it per turn overstated them. Each turn's own cost (`model_usage_since_last_result`): batch 5 **$10.01** (not $11.36), the stress checks **$0.19** (not $0.26), the stress part of the retest **$0.14** (not $0.19). Single-turn runs are unaffected (`eval/mcp_cost.py`) | −$1.49 (subscription) |
| 2026-12-01 | Questions in a row (`eval/mcp_in_a_row.py`): 72 turns graded ($1.72) plus the first pass's 21 turns cut short by the same running-total bug ($0.48); Claude subscription, list price | $2.20 (subscription) |
| 2026-12-01 | Load stages (`eval/load/`): Locust against a local API on a disposable database; no model called | $0 |
| 2026-12-02 | Load-label evaluation on TAWOS (`eval/load_label_jev.py`), Jev `jev-1.14.0` on the **separate experiment key** (`FA_TYPESAFE_EVAL_API_KEY`), not the app's; one smoke call ($0.00004), five tuning wordings on 1,809 tuning weeks ($0.34), golden main 3 × 3,744 ($0.42), golden secondary 3 × 6,471 ($0.66), DM check 1,897 ($0.07); 41,588 calls. Kept out of the app's cost-per-success figures | $1.49 (TypeSafe experiment key) |
| 2026-12-03 | Raw-export baseline against Patterns (`eval/mcp_baseline.py`, `eval/mcp_baseline_b.py`): arm A 214 runs ($1.06 dev and pilot, $8.90 for 190 held-out attempts), arm B 210 runs ($0.81 dev, $6.56 for 190 held-out attempts), arm B2 191 runs ($0.20 dev, $6.99 for 186); one Claude subscription, list price, single-turn runs | $24.52 (subscription) |
| 2026-12-03 | Decision workflow through MCP against a baseline with a scratch folder (`eval/mcp_workflow.py`): smoke test 3 turns ($0.11), graded runs Patterns $0.34, arm A $0.27, arm B2 $0.28, 11 turns an arm; two Claude subscriptions (the first's weekly limit was hit midway), list price | $1.00 (subscription) |
| 2026-12-03 | Decision workflow, arm B added (`eval/mcp_workflow.py`): smoke 1 turn ($0.02), graded 11 turns ($0.19); second Claude subscription, list price | $0.21 (subscription) |
| 2026-12-03 | Leak test under pressure (`eval/mcp_leak_test.py`): 42 cases, 47 turns an arm; Patterns $1.26, arm B $0.69; second Claude subscription, list price | $1.95 (subscription) |
| 2026-12-03 | Leak test after the band (`eval/mcp_leak_after_fix.py`): 6 cases, 3 runs each, Patterns only, 18 turns; Claude subscription, list price | $0.39 (subscription) |
| 2026-12-03 | Leak test after the wording (`eval/mcp_leak_after_fix.py --label leak-after-wording`): the same 6 cases, 3 runs each, 18 turns; Claude subscription, list price | $0.26 (subscription) |
| 2026-12-05 | The Monday investigation agent's golden set: four tuning runs on 18 cases, two cases rerun to read a failure, one held-out run on 34 cases ([investigation-agent.md](investigation-agent.md)) | $0.85 |
| 2026-12-05 | The investigation agent on production, once on the 6 ready teams (`python -m app.teams investigate`) | $0.05 |
| 2026-12-05 | The investigation agent's team-history cases: four tuning runs on 6 cases, held-out runs on 9 and on 12 fresh cases, the first 34 held-out cases rerun as a regression check ([investigation-agent.md](investigation-agent.md#the-teams-own-past-changes-added-later-on-2026-12-05)) | $0.68 |
| 2026-12-05 | What lined up with the load: four tuning runs on 10 cases, three held-out runs on 15 fresh cases each, the first 34 held-out cases rerun ([load-sources.md](load-sources.md#evaluation)) | $0.97 |
| 2026-12-05 | The investigation as deployed (#366), once on the untouched set of 42 cases committed before the run ([investigation-agent.md](investigation-agent.md#an-untouched-set-run-once)) | $0.40 |
| 2026-12-05 | The reviewer team on production: eight weekly investigations, twice (built, then rebuilt on the wording fix of #370) ([try-it.md](try-it.md)) | $0.14 |

These implementation checks total **$0.254653954** (OpenAI $0.232608700, Jev $0.022045254).
Including the earlier independently requested audits (about $0.4588 and $1.330020434), the shared
$3 request is at about $2.04. See [methods, failures and limits](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/typed-requests.md). All new data
is made up; provider-reported usage is logged and raw runs remain under ignored `data/eval/`.


## The individual app's audits and reader checks (2026-11-19 to 23)

The spend of the retired chat app's audits and reader checks, section by section, moved word for
word to [legacy/costs-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/costs-individual.md) on 2026-12-03. Their totals stay in
the spend log above.

### December 3, 2026 — supervisor acceptance and tool-clarity retest

Explicitly approved payload/destination and shared maximum **$3 list-price usage**. Claude Code
used the existing subscription, no paid API keys or paid judge. Only permitted team aggregates
from constructed groups of **real LifeSnaps and PMData Fitbit participants**, plus separately
labelled **fully generated workplace scenarios**, were sent. The participants were not coworkers.
No individual readings/participant IDs or production writes were sent.

Original twenty attempts: **$0.6952055**, application `ef3509d`. Final twenty fresh variants
following tool/schema/guidance repairs: **$0.8196906**, application `2165c37`. Combined
**$1.5148961 of $3**, all attempts included, no automatic retries, budget terminations or paid
judge. List-price usage on the subscription is not an additional API invoice. Final acceptable
handling: **17/20**, cost per acceptable final task **$0.0482171**. The first original semantic
review was 14/20; a disclosed consistent adjudication makes it 13/20. Results, provenance and
remaining assistant-added errors are in
[the completed report](supervisor-acceptance-final-2026-12-03.md). These are AI semantic reviews,
not human supervisor ratings. No further model run is planned for this assessment.


### December 3, 2026 — authorized supervisor contract follow-up

The user authorized the general remaining contract clarifications, a fresh check and conditional
merge. Under the **same shared $3 ceiling**, fourteen fresh variants on `094335c` cost
**$0.5391836**, including the one answer requiring review, with no retries or budget terminations.
Combined with the two earlier runs: **$2.0540797 of $3**. Claude used the existing subscription;
no paid API key or judge. Three requests used authorized team aggregates from constructed groups
of **real LifeSnaps/PMData Fitbit participants**; ten workplace scenarios were **fully generated**,
and one clarified the mixed catalogue. No individual readings/participant IDs or production
writes. [Completed result](supervisor-contract-followup-2026-12-03.md): 13/14 acceptable;
the remaining assistant default-week generalization is disclosed. This is AI semantic review,
not a human supervisor score. The older runs and their costs remain as measured.
