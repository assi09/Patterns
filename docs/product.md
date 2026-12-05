# Product design

What the app does for its user and the decisions behind it. [architecture.md](architecture.md)
covers how it is built. Sections marked *open* are not decided yet.

> **2026-11-25: the product is now the team** ([pivot.md](pivot.md)). Its users are a supervisor
> and the team's HR contact; members connect their data and choose what to share. The first two
> sections describe it. From "Screens of the individual app" on, the sections describe the
> individual app as designed and built until then; it is kept in the code behind
> `FA_PERSONAL_FEATURES` (off) and tagged `v0.9-personal`, and none of it is planned.

## Screens now (since 2026-11-25)

| Who | Screens |
|---|---|
| **Member** | Today (their own data and the nightly pulse), Inbox, Settings: Google Health, Google Calendar, assistants (MCP), Your teams (join with a code, the three consents: team figures, named weekly levels, check-in alerts; a consent to an earlier check-in rule shows as paused until agreed again), and their own check-in alert page with Send it now and Stop this alert |
| **Supervisor** | Today, **Team** (the Monday briefing with **What stood out** under it: up to three findings picked by fixed rules, with a summary the investigation agent may word, since 2026-12-05 ([investigation-agent.md](investigation-agent.md)), team board, weekly report, meeting load, alerts, decisions and team changes with "Plan a change", **View all team metrics** for any finished week with each metric's evidence, notes, invite, the HR contact), **Check-ins**, Inbox, Settings (including assistants through MCP) |
| **HR contact** | **Check-ins**, Inbox, Settings. Signs up through the supervisor's emailed invitation ([escalation.md](escalation.md)); cannot connect an assistant |

## User and problem

**The team product.** A supervisor responsible for a group of employees wants to know how the team
is doing (sleep, recovery, activity, meeting load) and whether a change to how the team works
helped, without seeing or asking about anyone's own data. Each member wears a Fitbit and chooses
what to share. The app gives the supervisor team-level figures from at least 5 people, each with
its evidence, a Monday briefing and a playbook of team changes. When one member who opted in shows
a sustained, extreme change, the team's HR contact is asked to check in, with the member told
first and able to stop it; since `checkin-v4` (on Dr. Romani's review, live since 2026-12-03) the
supervisor never receives an individual alert ([escalation.md](escalation.md)). Why this problem matters, with
published evidence and the frequencies from our real-data runs: [problem.md](problem.md).

**The individual app (until 2026-11-25).** The user wears a Fitbit (Fitbit Air) and has months of data. The Fitbit app shows daily scores and
simple charts, but answering *"why was my recovery low this week?"* or *"did training more change
my sleep?"* still means scrolling through screens and comparing numbers by hand. The app never
connects one metric to another, or the present to the user's own past.

The app answers those questions from the user's own data, and every number it shows can be traced
to a computed statistic.

The individual app's design (its screens, logging, personal experiments, the morning check-in, which data is trusted, experts, routing, asking, what the agent may do, and its open and never-built parts) is in [legacy/product-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/product-individual.md).

## Recovery score

A deterministic score from 0 to 100, modeled on the inputs Bevel uses for its recovery score.
50 means a typical day for this person.

1. **Personal baseline.** For each input, today's value is compared with the person's own recent
   history: a robust z-score against the median and spread of the previous 28 to 60 days.
2. **Direction.** Each input is signed so that positive means better than usual:

   | Input | Better when |
   |---|---|
   | HRV (RMSSD during sleep) | higher |
   | Resting heart rate | lower |
   | Respiratory rate | lower |
   | Skin temperature variation | closer to baseline, in either direction |
   | Sleep: minutes asleep and efficiency | higher |

3. **Combination.** A weighted sum, with HRV and resting heart rate weighted most, mapped to 0 to
   100. Weights are fixed in code and versioned (`recovery_v1`, ...). They are not fitted to the
   user's check-ins, because a few weeks of ratings are too few to fit weights without fitting
   noise.
4. **Breakdown.** Every score lists each input's deviation and its contribution in points, so the
   app and the agent can explain it.
5. **Missing data.** No HRV or resting heart rate from last night means no score that day, not an
   estimate. Too little history for a baseline also means no score.

## Rules for every answer

- Numbers come from deterministic tools; the model only chooses what to compute and writes text
  that cites evidence.
- Nothing medical: no diagnosis, condition, treatment, medication, supplements, diets or "see a
  doctor". The app describes patterns in the user's own data and coaches everyday habits.
- **Coaching (since 2026-10-28):** asked how to improve, the agent suggests at most two everyday
  habits (bedtime and schedule, wind-down, evening screens or caffeine timing, naps, training load
  and rest, movement breaks), each a claim of kind `suggestion` that must cite a real pattern in
  the person's own data and be worded as an option; it then offers a reminder or a test. With no
  pattern to stand on, it says so and offers a test instead of generic tips. The advice guard
  flags only medical sentences.
- A claim the verifier cannot match to evidence is repaired once, then dropped.

## Evaluation tied to these decisions

- **Recovery score:** rank correlation of our score and of Fitbit readiness with the morning
  check-in over the same days, and the days where the two disagree most. With one or two people
  and a few weeks of data this is a pilot comparison, and is reported as such.
- **Routing:** accuracy, latency and cost of Jev against an LLM router and the keyword rule, on a
  labeled set of questions.
- **Experts:** the same evaluation suite run on the expert system and on a single general agent,
  to show whether the split is worth it.

<a id="teams-planned"></a>

## Teams

A supervisor can invite employees into a team and receives a weekly report on the team's
patterns: aggregates of each member's change against their own baseline, never anyone's own
values, and nothing built from fewer than 5 people. Employees join with a code after a consent
screen and can leave at any time. Separately, each person may opt in to showing the supervisor
their own weekly recovery, sleep, strain and stress levels, against their own baseline. See
[teams.md](teams.md) and, for the two new scores, [scores.md](scores.md).
