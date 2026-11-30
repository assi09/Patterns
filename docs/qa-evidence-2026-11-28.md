# Team QA evidence, November 28

[Jad’s PR #265](https://github.com/assi09/Patterns/pull/265) is open at `10ee0c7`. It supplies a threat model, Failure Matrix, scenarios and execution checklists prepared against `2b31471`. Jad reports checking Markdown links, references, case IDs, table structure, fences and whitespace. GitHub records successful [backend](https://github.com/assi09/Patterns/actions/runs/46053501131/job/140690361795), [mobile](https://github.com/assi09/Patterns/actions/runs/46053501233/job/140690361812) and both CodeQL language checks. The following audit uses merged main `552e01a` for the local retest.

| Checklist | Evidence of execution | Remaining evidence for Jad |
|---|---|---|
| Failure handling, CHAOS-01–10 | Local Health client tests exercised retry after rate limiting, bounded backoff, persistent timeouts, rejected sign-in and malformed responses. Observability tests exercised error scrubbing. The previously recorded API exercise passed 18/18 check-in and report scenarios, including consent, timer and role changes, at `46d6c4d`. | Partial coverage of the Failure Matrix. No final-candidate run record for the ten fault scenarios with healthy controls, post-failure state and recovery observations. |
| Load, LOAD-01–05 | CI runs PostgreSQL concurrency regressions. The MCP security suite checks call limiting. Neither produced latency percentiles or sustained throughput for the proposed workload. | All five load stages unmeasured. Agree thresholds before running and save concurrency, duration, throughput, p50/p95/p99, errors and recovery. |
| API contracts, CONTRACT-01–10 | Local API-reference tests compared documented routes with the generated schema and checked access declarations. Mobile CI ran TypeScript, Jest and web export. | No recorded comparison across real API responses, mobile types and mocks for all ten contracts, including their failure and withheld states. |
| Fresh installation, QA-01–06 | CI installed backend dependencies on Ubuntu with Python 3.13 and PostgreSQL 16, and mobile dependencies with Node 22 and npm ci. | No recorded independent README walkthrough covering setup, migrations, a frontend request reaching that API, account approval, default flags and persistence after restart. |

## Local retest

From `backend/` on `552e01a`, using the project virtual environment:

```sh
python -m pytest -q tests/test_health_client.py tests/test_observability.py tests/test_api_reference.py tests/test_note_screen.py
```

Expected: ordinary regressions pass; the six documented privacy misses remain visible until fixed. Actual: **43 passed, 6 xfailed in 13.29 seconds**. This used the existing checkout and fake test transports.

## Security, regressions and decisions

- The [strict MCP run](../eval/results/mcp_red_team_2026-11-27.json) passed **84/84** at `fa23400`, including 36 change-memory cases. The earlier strict suite passed 48/48 at `e95c832`. These are successive suites with overlapping cases. The [scripted memory run](../eval/results/change_memory_scripted_2026-11-27.json) at `c879de8` passed **11/11** milestone cases and **5/5** review regressions. The [live rehearsal](../eval/change_memory_rehearsal.md) has its own scores.
- [Privacy issue #246](https://github.com/assi09/Patterns/issues/246) was closed as “completed” on November 28 Beirut time. **The technical gap persists on main.** Three health or absence examples still fail the expected refusal through each of the app and MCP paths. The six strict xfails account for every expected failure above. Keep the synthetic-only demo-note restriction and have Jad reconcile the tracker with a verified fix or an explicit risk acceptance. Closure alone establishes neither.
- **Check-ins retain checkin-v1.** The [rule comparison](evaluation.md#candidate-rules-2026-11-26) remains evaluation-only. On the held-out group, the candidate detected 79/111 large planted changes in observable weeks versus 41/111 for v1. Both fired in 0/150 ordinary weeks. Across the three groups v1 fired in 0/552 unlabeled ordinary weeks; the real false-positive rate is unknown. No production switch is recorded.
