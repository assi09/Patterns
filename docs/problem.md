# User, problem and evidence

Who Patterns is for, what problem it solves, what published research says about that problem, and
how often it showed up in our own real-data runs. Every outside claim cites its source, listed at
the end. Every figure from our own runs names its file and revision. What Patterns does **not**
claim is stated as well. Written 2026-11-30.

## In one paragraph

A supervisor is responsible for how their team works: its meetings, its evenings, its deadlines.
Those working conditions shape how the team sleeps and recovers. Yet today the supervisor finds out
that a team is being worn down late, indirectly, or never. **Patterns closes that gap in three
steps:**

1. **Understand.** Every Monday the supervisor sees how the team's sleep, recovery and activity
   changed, next to its meeting load, from at least 5 people and never one person's values.
2. **Decide.** The supervisor picks a team-level change from a short playbook: an evening meeting
   boundary, a meeting-free day, breaks between meetings, or a team step goal.
3. **Act and follow up.** The supervisor can do all of this from the assistant they already use
   (Claude, Codex) through MCP. Patterns then reports what followed.

Every figure is computed by deterministic, tested code, never by the language model, so the same
data always gives the same figure and anyone can recompute it.

## The user

**Primary:** a supervisor or department head responsible for a team of at least 5 people.
**Secondary:** the team's HR contact, who sees check-in alerts only.
**Prospective programme owner:** an employee or campus wellness-centre director, who could
coordinate a pilot while supervisors remain the users of the team view. Dr. Maya Romani's
[AUB faculty profile](https://www.aub.edu/Pages/profile.aspx?memberid=mr39) documents such an
institutional role. Her interest in a possible pilot is [reported by the team](expert-feedback.md),
not an agreed pilot or evidence of use. No institutional workflow has yet been observed or
measured, so this role does not supply a second verified workflow trace.
**Members** wear a Fitbit, connect it, and choose what to share. They are the people the product
serves, but they are not the ones who use the team view.

Why the supervisor, and not each employee? Two reasons:
- The supervisor controls the conditions that matter: when meetings happen, how many there are,
  and whether evenings stay free.
- Managers shape their teams' experience more than anything else Gallup measures. Gallup
  estimates that managers account for at least 70% of the variance in engagement across business
  units [11].

## The problem, with evidence

### 1. Work strain is common, and it costs sleep

- **40% of employees worldwide** said they felt a lot of stress during the previous day (Gallup,
  State of the Global Workplace 2025) [1].
- The WHO classifies burn-out as an **occupational phenomenon**, resulting from "chronic
  workplace stress that has not been successfully managed". It is placed in ICD-11 as a factor
  related to work, not as a medical condition [2].
- Insufficient sleep among workers costs the US up to **$411 billion a year** (2.28% of GDP) and
  about **1.23 million working days**, through absence and through working below capacity (RAND,
  2016) [3].

### 2. The causes are conditions a supervisor controls

- **Workload and after-hours work prevent recovery.** In Sonnentag's stressor-detachment
  research, workload predicts low psychological detachment from work. Low detachment in turn
  predicts strain, exhaustion and worse self-reported sleep [4].
- **The workday is spreading into the evening.** Across Microsoft 365, meetings after 8 p.m.
  rose 16% year over year, and 29% of active workers are back in their inbox by 10 p.m. (Work
  Trend Index, 2025) [5].
- **A shared workload moves a whole group's sleep at once.** StudentLife followed one class of
  48 students with smartphone sensing for a 10-week term. As the term went on and the workload
  increased, stress rose while sleep, activity and conversation dropped off, across the group
  (Wang et al., UbiComp 2014) [22]. Its limits: these are students, not employees; the data is
  from 2013; sleep is estimated from the phone; and the pattern is observed together over the
  term, not shown to be caused by the workload. It is the closest published case to ours: one
  group under one schedule, measured passively.
- **The strain shows in signals a wearable records.** A systematic review found that higher
  occupational stress goes with lower heart rate variability [6]. Consumer sleep trackers,
  including a Fitbit, detected sleep about as well as research actigraphy against
  polysomnography in the lab [7].

### 3. Supervisors find out late, if at all

- In Mind's workplace survey of 43,892 UK employees, **only 42%** thought their manager could
  spot that they were struggling, and **84%** said they would keep coming to work while their
  mental health was poor (2017/18) [8].
- Working while unwell (presenteeism) is common enough to be its own field of study [9]. It means
  absence data, the signal a supervisor does get, arrives late.
- The usual sources are lagging or indirect: periodic surveys, sick days, people leaving. None of
  them shows a supervisor *this* week that *this* launch or *this* run of late meetings is wearing
  the team down.

### 4. What employers usually do mostly does not work

- **Programs aimed at individuals show little effect.**
  - A randomized trial of a workplace wellness program covered 160 worksites and about 33,000
    employees. After 18 months, it found no significant effect on clinical markers, health
    spending or employment outcomes (Song and Baicker, JAMA 2019) [10].
  - Across 46,336 workers in 233 organisations, those who took part in resilience training,
    mindfulness or well-being apps were no better off than those who did not (Fleming, 2024; a
    cross-sectional study) [12].
- **Changing the work itself does better.**
  - In a meta-analysis of controlled trials on physician burnout, interventions aimed at the
    organisation (mostly workload and schedule changes) had more than twice the effect of those
    aimed at the individual: standardized mean difference −0.45 against −0.18 (Panagioti et al.,
    JAMA Internal Medicine 2017) [13].
  - In a cluster-randomized trial at an IT firm, a program changed how teams worked: employees
    got more control over their work time, and supervisors were trained to support it. It
    increased actigraphy-measured sleep by **8 minutes a night** and reduced insufficient sleep
    (Olson et al., Sleep Health 2015) [14]. Supervisors were part of the change itself.
  - NIOSH's Total Worker Health hierarchy puts it in order: first remove or change the working
    conditions that harm workers, and only then encourage individual behaviour change [15].
  - Meeting-free days were linked to less self-reported stress in 76 companies (Laker et al., MIT
    Sloan Management Review 2022). This is survey evidence, weaker than the trials above [16].

### 5. Employees fear what an employer does with their health data

In a workplace step-sharing campaign, privacy concerns differed between those who joined and
those who opted out, and they changed over time [17]. Studies of wearables at work also raise
data privacy and the use of data against employees as central concerns [18].

**What follows:** a useful tool has to act at the level of the team's working conditions. It has
to show the supervisor early, in weekly figures. And it has to earn the members' trust by never
showing one person's data. Those are Patterns' three design rules.

## The workflow, traced: today and with Patterns

A documented case: the **synthetic demo team** of 8 made-up people on production. Its figures
were rehearsed in the browser and through MCP on 2026-11-26 ([rehearsal-2026-11-26.md](rehearsal-2026-11-26.md)).
The team's time asleep was lower from Nov 2 to 22 (a median of −46 min against Sep 28 to Oct 25,
in 8 of 8 people), and its calendars were busier in the same weeks.

| Step | Today | With Patterns |
|---|---|---|
| The change starts (Nov 2) | Nothing reaches the supervisor. People keep coming to work [8, 9] | Members' data syncs automatically |
| Three weeks in (Nov 22) | Still nothing, unless someone speaks up: under half think their manager would notice [8] | A weekly report is made every Monday |
| The Monday after (Nov 23) | — | The briefing says: "Time asleep has been lower for 3 weeks running: median change −46 min against Sep 28 to Oct 25 (8 of 8 people)", then the calendar for the same weeks. Every number opens to its evidence |
| Deciding | A guess, or a generic wellness offer that has shown little effect [10, 12] | The supervisor picks a playbook change, such as an evening meeting boundary for two weeks |
| Following up | No way to see whether anything changed | The weekly figures that follow, and whether the calendar shows the change was kept, are recorded with the decision. A later assistant can retrieve them ([change-memory.md](change-memory.md)) |

**The delay** is the gap between the first row and the moment the supervisor would hear about it.
With Patterns that is the Monday after the first scanned week. Today it is open-ended. **The risk**
is the period in between: the strain goes on, with the costs in section 1.

## How often it matters: our own real-data runs

These figures come from real people's Fitbit data: LifeSnaps and PMData, 67 people grouped into 11
teams of 1 to 13, 320 team-weeks. They are not coworkers and no workplace events are recorded, so
these numbers measure **how often Patterns speaks and when it can speak**. They do not measure how
often real teams are overloaded.

| What | Result | Source |
|---|---|---|
| Team-weeks with a report | **149 of 320**. The other 171 were withheld because fewer than 5 people had enough data. Teams under 5 never reported; a LifeSnaps team of 5 reported in 2 of 36 weeks, and a PMData team of 5 in 17 of 17 | `eval/results/varied_teams_2026-11-28.json`, app code `4eea6c0` |
| Reports that said something | **8 of 149**: 6 with a team metric that changed that week, 2 with a sustained change worth the supervisor's attention. The other 141 were quiet | same; the per-week cases in the git-ignored `data/eval/varied_teams/cases.jsonl` |
| False alarms on shuffled data | At least one metric flagged in **16 of 1,070** shuffled runs (1.5%) | `eval/results/report_power_real_2026-11-28.json` |
| A planted change in every member (−60 min of sleep) | Found in **31–67%** of weeks in teams of 5 to 13. Smaller teams miss more | same |
| Check-in alert for one person, ordinary weeks | **1 of 552** person-weeks | [current.md](current.md), `checkin-v2` |

**What this means for the product:** Patterns stays quiet most weeks and rarely raises a false
alarm. When it does speak, it is worth reading. The cost is sensitivity: in small teams it misses
many real changes, and it says so when readings are too thin.

## Why deterministic code computes the findings

The model never computes a number. Code computes every figure, writes the briefing and decides
when a figure may be shown. The model is used where language helps: answering a supervisor's
free-form questions through MCP. Until 2026-12-01 it also selected highlights when there were
several priority findings and matched team events; that was removed because on real weeks it never
had a choice to make ([architecture.md](architecture.md#where-the-agent-decides-and-why-not-rules)).

- **Research supports this split.** A Google study of an LLM agent for wearable data found that
  plain LLMs struggle with the numerical reasoning wearable data needs. Tool use and code
  generation are what made the answers accurate [19].
- **Our results show it holds.**
  - Independent recomputation agreed with the app on **6,080 of 6,080** metric-weeks in each of
    two arms.
  - The app and MCP agreed on **8,320 of 8,320** figures.
  - The weekly report passed **12,067 checks** through MCP with 0 failures.
  - Claude answered **741 of 743** held-out questions through MCP correctly. Both failures were
    the assistant computing its own probability ("about 38%"), not a figure from Patterns; after
    the fix it did so in 0 of 86 retest answers, and the golden set's 200 held-out answers were
    all grounded in Patterns' figures.
  - All of these are in [current.md](current.md) with their revisions; the first three were rerun
    on the ten-metric release on 2026-12-04.
- **Earlier evidence from the retired individual app.** Our own held-out benchmark on real
  people's data, from that app, scored code at **99.7%**, our agent at 97.0% and a plain chatbot
  at 69.1% ([current.md](current.md)).

**Deterministic does not mean infallible.** The same input always gives the same output, which
makes every figure testable and reproducible. Whether the statistics are sensitive enough is a
separate question, answered above.

## Acting through the assistant the supervisor already uses

Through the MCP server, a supervisor's own assistant (Claude, Codex) can do three things:
- read the same figures and evidence as the app;
- look up past decisions and what followed them;
- record a new team decision, which waits for the supervisor's confirmation in the app.

Patterns itself does not edit anyone's calendar. The supervisor makes the change, or asks their
assistant to make it with the assistant's own calendar access. **That calendar step is not part of
our tests.** Patterns then reads what followed: the weekly figures, and whether the calendar shows
that the change was kept.

## Why it matters beyond wellbeing, and what we do not claim

Published studies link wellbeing to productivity:
- In a field study of 1,793 call-centre workers, people made **more sales in weeks they were
  happier**, an effect the authors estimate as causal (Bellet, De Neve and Ward, Management
  Science 2024) [20].
- In laboratory experiments, people who were randomly made happier were about **12% more
  productive** (Oswald, Proto and Sgroi, 2015) [21].
- Insufficient sleep costs output through both absence and presenteeism [3].

**Patterns does not measure productivity and makes no productivity claim.** It also does not
claim to:
- improve anyone's health;
- show that a team change *caused* what followed (outcomes read as "what followed", never "it
  worked");
- know its false-alarm rate in a real workplace;
- have been verified on a live Google connection at scale (the real-data runs enter days through
  the same code path, `save_daily`).

It gives a supervisor early, honest, team-level evidence about the conditions they control, and a
record of what they tried.

## References

1. Gallup. *State of the Global Workplace: 2025 Report.* [gallup.com](https://www.gallup.com/workplace/645416/state-global-workplace-2025-report.aspx)
2. World Health Organization. *Burn-out an "occupational phenomenon": International Classification of Diseases.* 2019. [who.int](https://www.who.int/news-room/detail/28-05-2019-burn-out-an-occupational-phenomenon-international-classification-of-diseases)
3. Hafner M, Stepanek M, Taylor J, Troxel WM, van Stolk C. *Why Sleep Matters: The Economic Costs of Insufficient Sleep.* RAND, RR-1791, 2016. [rand.org](https://www.rand.org/pubs/research_reports/RR1791)
4. Sonnentag S, Fritz C. Recovery from job stress: the stressor-detachment model as an integrative framework. *Journal of Organizational Behavior* 36(S1), 2015; and Wendsche J, Lohmann-Haislah A. A meta-analysis on antecedents and outcomes of detachment from work. *Frontiers in Psychology* 7:2072, 2017. [stacks.cdc.gov](https://stacks.cdc.gov/view/cdc/203151), [frontiersin.org](https://www.frontiersin.org/articles/10.3389/fpsyg.2016.02072/full)
5. Microsoft. *Breaking down the infinite workday.* Work Trend Index special report, June 2025. [microsoft.com](https://microsoft.com/en-us/worklab/work-trend-index/breaking-down-infinite-workday)
6. Järvelin-Pasanen S, Sinikallio S, Tarvainen MP. Heart rate variability and occupational stress: systematic review. *Industrial Health* 56(6):500–511, 2018. [PubMed 29910218](https://pubmed.ncbi.nlm.nih.gov/29910218/)
7. Chinoy ED, et al. Performance of seven consumer sleep-tracking devices compared with polysomnography. *Sleep* 44(5), 2021. [PMC8120339](https://pmc.ncbi.nlm.nih.gov/articles/PMC8120339)
8. Mind. *Workplace Wellbeing Index 2017/18: Insights Report.* [mind.org.uk](https://www.mind.org.uk/media-a/4784/workplace-wellbeing-index-insights-report-2017-18.pdf)
9. Johns G. Presenteeism in the workplace: a review and research agenda. *Journal of Organizational Behavior* 31(4):519–542, 2010. doi:10.1002/job.630
10. Song Z, Baicker K. Effect of a workplace wellness program on employee health and economic outcomes: a randomized clinical trial. *JAMA* 321(15):1491–1501, 2019. doi:10.1001/jama.2019.3307
11. Beck R, Harter J. Managers account for 70% of variance in employee engagement. *Gallup Business Journal*, 2015. [gallup.com](https://news.gallup.com/businessjournal/182792/managers-account-variance-employee-engagement.aspx)
12. Fleming WJ. Employee well-being outcomes from individual-level mental health interventions: cross-sectional evidence from the United Kingdom. *Industrial Relations Journal* 55(2):162–182, 2024. doi:10.1111/irj.12418
13. Panagioti M, Panagopoulou E, Bower P, et al. Controlled interventions to reduce burnout in physicians: a systematic review and meta-analysis. *JAMA Internal Medicine* 177(2):195–205, 2017.
14. Olson R, Crain TL, Bodner TE, et al. A workplace intervention improves sleep: results from the randomized controlled Work, Family, and Health Study. *Sleep Health* 1(1), 2015. [stacks.cdc.gov](https://stacks.cdc.gov/view/cdc/116639)
15. NIOSH. *Hierarchy of Controls Applied to NIOSH Total Worker Health.* [cdc.gov](https://www.cdc.gov/niosh/twh/php/hierarchy)
16. Laker B, Pereira V, Budhwar P, Malik A. The surprising impact of meeting-free days. *MIT Sloan Management Review*, 2022. [sloanreview.mit.edu](https://sloanreview.mit.edu/article/the-surprising-impact-of-meeting-free-days)
17. Gorm N, Shklovski I. Sharing steps in the workplace: changing privacy concerns over time. *CHI 2016.* doi:10.1145/2858036.2858352
18. *Wearable biosensors in the workplace: perceptions and perspectives.* [PMC9289157](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9289157/)
19. Merrill MA, Paruchuri A, Rezaei N, et al. Transforming wearable data into personal health insights using large language model agents. arXiv:2406.06464, 2024; *Nature Communications*, 2026. [arXiv](https://arxiv.org/abs/2406.06464)
20. Bellet CS, De Neve J-E, Ward G. Does employee happiness have an impact on productivity? *Management Science* 70(3):1656–1679, 2024. [RePEc](https://ideas.repec.org/a/inm/ormnsc/v70y2024i3p1656-1679.html)
21. Oswald AJ, Proto E, Sgroi D. Happiness and productivity. *Journal of Labor Economics* 33(4):789–822, 2015. doi:10.1086/681096
22. Wang R, Chen F, Chen Z, et al. StudentLife: assessing mental health, academic performance and behavioral trends of college students using smartphones. *UbiComp 2014.* doi:10.1145/2632048.2632054. [PDF](https://www.cs.columbia.edu/~xia/publication/ubicomp14-studentlife/ubicomp14-studentlife.pdf)
