# R6.2 dynamic update candidate

Status: CANDIDATE — synthetic dynamic workload and regression gates passed.
Date: 2026-12-10. Baseline: a563551 (R6.1).

## Defects and changes

1. A fixed ready-queue limit of 2000 discarded valid roots. Retain overflow in a deduplicated FIFO deferred set and refill the ready queue in bounded batches. Include deferred/active work in diagnostics and clear it on settings reload.
2. Mutation root deduplication used pairwise contains checks (worst-case O(n^2)). Use a set of actual element roots and parent-chain membership checks (O(n*h)). Preserve exact-node scans for Latin text and previously marked elements to revoke stale styling.
3. Per-node trailing debounce could starve continuous text updates and create thousands of timers. Use a shared timer with per-node due times and 1000 ms maximum debounce wait, then enqueue the latest text. Cancel the shared timer and clear pending entries on settings reload.
4. Increase the per-drain root limit to 64 while preserving the existing 8 ms target and idle-time checks.

## Controlled browser experiment

Windows, existing Playwright Chromium 1243, isolated profile, loopback synthetic content, default safe DOM mode. One run per build; results are descriptive, not statistical guarantees.

| Scenario | R6.1 | R6.2 |
| --- | ---: | ---: |
| Sibling insertion correct / total | 2000/3500 | 3500/3500 |
| Character burst correct / total | 2000/2600 | 2600/2600 |
| Cumulative dropped jobs | 2100 | 0 |
| Sibling insertion max 50 ms timer gap | 839.5 ms | 71.3 ms |
| Character burst max timer gap | 161.7 ms | 112.6 ms |
| Sibling phase elapsed incl. settling | 5628.49 ms | 1973.05 ms |
| Character phase elapsed incl. settling | 4822.75 ms | 1624.78 ms |
| Stream (12 nodes, 36 updates, 80 ms interval): recognized before end | No | Yes |
| Final stream correct / total | 12/12 | 12/12 |

Candidate diagnostics: peak pending queue 3500, 1500 deferred after sibling insertion and 2100 cumulative after character burst; all pending scan and character queues drained at phase endpoints. No wrappers or diagnostic errors. Baseline script intentionally returned 1 for failing correctness gates; candidate returned 0 (6/6 checks).

Regression: existing 42 unit tests, JS syntax check, build, R3 mutation (4), R3 shadow lifecycle (14 including actual platform fonts), R5 adversarial (7), R6 scan lifecycle (5); all passed. Together with the new 6 checks, 78 check/test items passed. These are heterogeneous checks, not 78 separate test suites.

## Reproduce and evidence

Build the selected worktree, run:
```
python scripts/build.py
python tests/e2e/r6_dynamic_burst.py --output evidence/r6-performance/r62-candidate.json --chromium <existing Chromium executable>
```
For baseline, use the same script and extension built from a563551 in a separate worktree. Evidence files (local, ignored by existing Git policy): evidence/r6-performance/r62-baseline.json, r62-candidate.json, r62-regression/.

## Limits / next

The 2000 limit applies only to the ready queue, not total outstanding roots. Deferred roots and pending character entries may grow under sustained production faster than consumption. Disconnected nodes are rejected when handled; prolonged backlog and memory growth require R6.3 resource tests and further design. The shared timer flush and initial DOM snapshot still contain synchronous loops; 8 ms and 1000 ms are targets, not strict latency bounds. Aggressive DOM replacement under concurrent updates, prolonged streaming, real ChatGPT/Gemini and public sites, Chrome Stable installation and independent visual validation remain unverified. No push, merge or daily Chrome installation.
