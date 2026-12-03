# Frozen: TAWOS counts after each filter step, with the owner's gate (2026-12-02)

**Counts only. No model runs and no labels are computed.** The owner decided the filters, cap and
gate on 2026-12-02, after the first audit (`tawos_audit_questions_2026-12-02.md`) and its follow-up
(`tawos_audit_filters_2026-12-02.md`) had been seen. This file is committed before
`eval/tawos_filter_steps.py` is written or run, and it does not change after.

## Steps, applied in this order

The starting set (step 0) is every issue that is resolved (`Resolution_Date` set) and assigned
(`Assignee_ID` set): what a person-week needs.

1. **Pointed:** `Story_Point` is not NULL.
2. **Work set:** `Resolution` is one of Fixed, Done, Complete, Completed, Implemented, Deployed or
   Resolved (the owner's wider set). For reference, the count with Fixed and Done only is
   reported beside it; it is not used further.
3. **Points cap:** keep tickets with 1 ≤ `Story_Point` ≤ 100. Tickets outside the range are
   dropped, not clipped. The range is the one in the TAWOS README's own sample query. It is set
   here, before any label is computed.
4. **Usable week:** a person-week (ISO calendar week of `Resolution_Date`, UTC, from Monday) is
   kept only if the person had at least one step-3 ticket in at least **4 of the 8** calendar
   weeks before it. Empty calendar weeks count as weeks.
5. **At least 2 tickets:** the person-week has at least 2 step-3 tickets.

## Reported after each step

- tickets;
- persons (assignee ids, which are per project, so each is an upper bound on humans);
- person-weeks;
- the per-project split: tickets, persons and person-weeks by public project key.

## Gate (owner's, fixed now)

**At least 100 persons and 3,000 person-weeks**, counted on persons with at least 8 kept weeks.
- **Main analysis:** after step 5.
- **Secondary analysis:** after step 4, all usable weeks.

Both are reported against the gate, with the per-project split and DM's share. A miss is reported
as a miss.

## Privacy

The results hold counts only: no user id, no issue id or key, no text, no per-person row.

Results: `eval/results/tawos_filter_steps_2026-12-02.json`. Command, from the repository root,
with the throwaway container running: `python eval/tawos_filter_steps.py`.
