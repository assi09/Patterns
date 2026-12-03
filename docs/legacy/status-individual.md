# The individual app in the working log

> Moved word for word from [status.md](../status.md) on 2026-12-03. Only link targets were
> updated.

## 2026-11-23: follow-ups, checked at scale

From the Fitbit replay (`31c3ca9`) and the #195 backlog: exact missing dates (#217), "already kept"
only for the same words (#218), protected retry lengths and the message's own flags (#220),
"where did that come from?" (#221), Sentry below 3.0 so CI installs a version with its privacy
option (#222), chat recall (#223), food source, meal and nutrient edits (#225, with #229 fixing
"energy" read as food), calendar weeks and their weekdays or weekend (#228). Records: #216, #219,
#227. Not merged, with the measurement: #224, #226 and two experiment branches. An independent
bank of 191 cases worded by the large model confirmed source and recall, showed no gain for the
rest, and found a regression (the weekend dropped from heart-rate follow-ups) that calendar weeks
removed. Paid runs about $6.90 ([costs.md](../costs.md)).

**PR #195 merged on 2026-11-22** (structured request interpretation: metric, operation, threshold
and dates kept apart from the statistics, persistent conversation scope, food readback, corrected
drafts, guidance variants; see [typed-requests.md](typed-requests.md)). Its final independent audit
of `910da27` ([report](https://github.com/assi09/Patterns/blob/v0.9-personal/docs/independent-audit-910da27-final.md)): on the same 592 regression turns,
fully correct rose from 504 (85.1%) to 563 (95.1%); 42 of 48 newly worded turns were fully
correct; the small PHIA gate passed 24/24. It does **not** meet every original release gate: two
silent relative-period errors remain, and memory and food follow-ups are weaker. The audit cycle
ended there by decision; what is left is the [deferred backlog](https://github.com/assi09/Patterns/blob/v0.9-personal/docs/pr-195-followup-issues.md).

**The pilot started on 2026-11-17**: 10 testers invited for about two weeks, all listed as Google
test users, one team with Karim as supervisor. What was built and checked for it, and what is
left, is in [progress-2026-11-17.md](progress-2026-11-17.md).

## Open issues

> **The issues below are about the individual chat**, retired on 2026-11-25 behind `FA_PERSONAL_FEATURES`; none is planned. The open team issue is #246 (the note screen), in [plan.md](../plan.md).

### Agent reliability after PR #195 · November 22

PR #195 is merged; its final audit is summarised at the top of this page. The remaining agent
issues are recorded, with examples, in the [deferred backlog](https://github.com/assi09/Patterns/blob/v0.9-personal/docs/pr-195-followup-issues.md); no new
repair round is planned. The most important:

| Open issue | What a person can experience |
|---|---|
| Relative-period boundary roles | A block of days "ending on" or "starting after" an earlier window can be read with the wrong endpoint: a consistent but wrong window, answered without a question (2 silent cases in the final audit). |
| Whole-message policy after composition | When an overview is combined with a status or recall reply, a medical, fabrication or source-mixing flag can be dropped (found offline). |
| Protected retry counts | A retry can replace a requested length of days with a different one. |
| Food source, nutrient and filter edits | After a correct breakfast answer, asking for protein or all meals can get a false "unavailable" question. |
| Memory replacement | "After dinner now, rather than before breakfast" is treated as already kept; the explicit "replace ... with ..." works. No unconfirmed deletion happens. |

The older numbered issues below keep their original numbers.

1. ~~Text can mention a metric no evidence covers.~~ Fixed in PR #30: the verifier rejects a claim
   or summary that names a metric its evidence does not cover (distinctive terms only, such as
   "HRV" or "time asleep", not "sleep").
2. **Consult policy A vs B** is undecided ([experiments.md](../experiments.md#consult-policy-a-vs-b-2026-10-23));
   A stays until the evaluation compares both on the full scenario set.
3. ~~False positives across many tests.~~ Fixed in PR #34: a run's own tests are corrected
   together. On 200 synthetic people with nothing planted, runs reporting something false fell from
   56% to 6%; planted changes were still found 92-98% of the time. Trade-off: a borderline change
   found only by the weaker change-point test can now be rejected; the repair message says to
   confirm it with `compare_windows`, which the model has not yet been seen doing (it dropped the
   claim instead).
4. **Answers do not always address the question asked.** Partly fixed in PR #35: when the router
   says a question needs another expert's data and no verified claim draws on it, the answer goes
   back once, and if still missing it carries a fixed note saying that part is not covered (a
   needed expert without data gets a note too). Seen working once: "Does exercising more change how
   I sleep?" ended with the note instead of silently skipping exercise. Not yet seen: the repair
   actually adding the missing part (its wording was fixed after the first try, because it asked
   for a claim the ownership rule rejects; untested since).
5. **Router evaluation completed.** The labelled held-out evaluation and baseline comparison are recorded in [legacy/evaluation-individual.md](evaluation-individual.md#the-router-and-rag-on-held-out-sets-2026-11-16). The thresholds remain hand-set.
6. **Evaluation scenarios must be detectable.** A planted 8 ms HRV drop came out as 3 ms in the
   data (not significant); each scenario's planted effect should be checked with the deterministic
   tools before it is used to grade the agent.
7. **Cosmetic:** the model sometimes wraps quoted values in quote marks ("6 h 57 min").
8. ~~Not wired yet.~~ Fixed in PR #45: `POST /chat` runs `ask()` with the person's history and
   memory, and the Ask screen uses it.
9. **Follow-ups and memory recompute instead of citing.** Earlier answers' and findings' evidence
   is re-attached and citable, but the model recomputed every time, even after the prompt said to
   cite it. Since the per-run correction, this has a cost: in one run a sleep drop already verified
   in memory was lost, because the recomputed test did not survive the correction, while citing the
   stored one would have passed.
10. **The advice guard misses implied diagnoses.** It caught 18 of 20 advice sentences (the word
    check 2 of 20) with no false alarms; it missed "your body is fighting something off" and "your
    heart rhythm may be irregular". Not tuned on the same set; to be measured on a held-out set in
    the attack suite.
11. **A summary can overstate a non-significant difference.** Mostly fixed in PR #35: each clause
    that names a metric with a direction word needs a significant test of that metric in the run;
    it caught a summary describing an untested bedtime change. Limits: support is matched by metric,
    not by the comparison (a weekend claim passes if any significant bedtime test is in the run),
    and generic words are not checked ("your sleep got shorter" passed in a run whose claims said no
    clear change).
12. **Accepted risk: when Jev is down, the scope check is a word list.** Jev is the scope check and
    has always answered so far; the keyword fallback catches only listed words. Revisit if the
    attack suite shows it matters.
13. **Quick depth can run out before the test the question needs.** Asked about exercise and
    sleep at quick depth (8 tool calls), the model spent them on descriptions and change points, and
    the correlations that answer the question were refused as over budget.
14. **"No clear change" can hide a real one.** After the per-run correction rejected a real but
    borderline sleep drop, the model claimed "time asleep did not clearly change", which the
    verifier allows on non-significant evidence. Honest in statistical terms, misleading in plain
    words; the evaluation's planted scenarios will measure how often it happens. Improved in PR #54:
    a hedged sentence may say "a little less, though that could be normal variation", and the
    evidence card explains when a result is not clear once the answer's checks are counted.
15. ~~The agent has not yet proposed a fact in a real run.~~ Fixed in #118: a listener after each
    answer replaces `propose_fact`, and it hears these in real runs.
16. **Accounts have no email check and no password reset yet.** Anyone can sign up with any
    address (approval is the gate), and a forgotten password needs the owner (`python -m app.auth set-password`). Both need an email
    service. The log-in lock is kept in memory, so it resets on restart and is per server process. On
    the web the session token sits in localStorage, readable by any script on the page.
17. ~~Connecting Google Health from a phone needs the deployed backend.~~ Done: the API is on
    Railway and the web app on Vercel ([deployment.md](../deployment.md)). Kept for the record: Google sends the browser
    back to this server, which locally is `127.0.0.1` (accepted by the Desktop OAuth client) and
    unreachable from a phone. Deployment needs a public HTTPS address and a "Web application" OAuth
    client listing its `/google/callback`. Sign-ins in progress and running syncs are kept in
    memory, per server process.
18. **Fixed in the Settings screen.** After reading the Google callback result, it clears the parameter with `router.setParams({ google: undefined })`.
19. ~~No screen yet for facts the agent proposes.~~ Fixed in #121: memory cards in the chat and the
    inbox, and a memory page in Settings. Still open: Jev's routing and guard costs (about $0.00007
    a question) are not added to the stored cost of an answer.
20. **A verdict depends on how many tests the agent chose to run.** The same time-asleep drop on the
    same data was "no clear change" after 6 tests (adjusted p 0.096) and "a small real dip" after 5
    (0.04). The correction is right for each run, but the answer should not hinge on how many
    extra tests the model happened to run; options are a fixed family per question type or
    reporting borderline results as such. To be measured in the evaluation.
21. **The access log records Google's sign-in code.** The callback's address, code included, is
    written to the server's request log. The code works once and is used immediately, but the
    callback should be left out of request logging.
22. **Google labels our writes as "Cronometer"** in the Fitbit app (seen on the first real workout
    write). We send no `dataSource`; how Google picks the label is not documented yet.
23. **The router's consults are not always followed.** Asked "am i recovered today?", the router
    wanted activity too, but the Recovery lead never consulted it (a note says so), and it ran five
    correlation tests the question did not need.
24. **The recovery score is not validated.** Equal weights over three inputs, by design
    transparent; morning check-ins are the ground truth to compare it with once there are enough.
25. **Workouts and steps by hour need a Google Health connection**; the owner's Takeout fallback
    shows none.
26. **Not seen in a real run yet** (the day's chat cap was reached): sending an edited or retried
    question. It is covered by scripted tests. Pointers between conversations became episodes
    (#117), and a question about another chat worked in a real run.
27. **Answers stored before #64 keep the old note wording** ("does not cover the ... side").
28. **Some summaries still fall back to joined claims.** Down from 11 of 53, but 3 of the 8 rerun
    after the fixes still did, mostly on `why` and `change` questions
    ([experiments.md](../experiments.md#the-chat-end-to-end-2026-11-05)).
29. ~~An answer can repeat the question's premise.~~ `check_premise` tests it first (2026-11-09).
30. ~~A goal cannot be measured.~~ `goal_progress` counts the days that met a target the person set (2026-11-09).
31. ~~`day` and `lookup` take about three model calls.~~ One or two, measured 2026-11-09.
32. **Real data is harder than the synthetic sets.** The first real check (six questions) had two
    summaries fall back and one run end with no answer (`no_submission`, on a weekend bedtime
    question). `eval/real_check.py` repeats it, keeping answers in git-ignored `data/`. After a
    second reminder to submit, a rerun answered all six with no fallback, but that is one run, one
    still ended on its budget, and a `why` question took 15 calls and $0.05. Since measured at scale
    ([evaluation.md](../evaluation.md)): 82% on 46 real people.
33. ~~"Why" answers stop early.~~ Fixed 2026-11-16: once the premise check confirms a change, code
    tests every everyday driver (sleep, bedtime, time in bed, steps, Active Zone Minutes, strain,
    sedentary time) from its own change point, corrected for the number tested, and the agent may
    name only one that moved (`candidate_causes` in `strategy.py`). On the same 33 real-people why
    questions: 16 to 28 right; on the 25 answered both times (8 of the "before" run were model
    errors), 15 to 21 right, 8 questions fixed and 2 broken (p = 0.11). Synthetic checks over 20
    seeds find a planted cause and give none to a lone change.
34. **The team stress score does not track reported stress** (median rho -0.03 on PMData). Shown as
    "physical stress signs"; the consent text still says "stress" and changing it means asking
    members again. Undecided.
35. ~~Team checks do not catch names.~~ Fixed 2026-11-12: a question naming a member (by the name in
    their email) or asking after a name ("How is Sarah sleeping?", "Maya's recovery") is stopped in
    code, as are rankings and comparing part of the team with the rest (evaluation.md).
36. **Five-person teams rarely get an alert** (4 of 24 for a 1.2 SD sleep drop). A smaller team
    needs a bigger change; the floor cannot go lower.
37. ~~The team screens have only run on the mock.~~ Checked 2026-11-13 against the real API on a
    throwaway local Postgres with made-up members: a ready team, a withheld one, a paused overlap
    and a member's Teams page, light and dark, wide and phone width. It found one bug, fixed: a
    withheld week read "Steady" on every area; it now says "Not enough yet" and why.
38. **Blind grading is not done.** `eval/results/phia_blind_2026-11-10.csv` (51 answers) waits for
    Karim and Jad, and about 30 of the grader's readings should be checked by hand.
39. **Model calls sometimes fail in bursts** (8 of 33 in one evaluation run, 3 of 104 in another), well
    under the account's rate limits (5,000 requests and 2 million tokens a minute). The cause is not
    known yet: failures now store their error in the answer's trace (2026-11-16), so the next burst
    can be read in Railway.
40. **LifeSnaps sleep stages were wrong in the real-data evaluation** (found 2026-11-16).
    `sleep_*_ratio` compares a night's stage with the person's usual, not a share of the night, so
    each stage came out near the whole night. Fixed in `real_data.py` (no stages for LifeSnaps);
    earlier deep-sleep questions on LifeSnaps people were graded consistently but not on real stages.
41. **A how-to question in another language can find no passage** (found 2026-11-16). The search is
    given the question as asked; "comment faire une planche" falls below the similarity floor (0.38)
    while "how do I do a plank" finds it, and "combien de protéines par jour" works. Waiting, by
    Karim's decision: the fix would search an English version of the question, at a small cost per
    question.
