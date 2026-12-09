# R6.1 large-page performance candidate

Status: CANDIDATE — local synthetic browser validation passed; real-site validation pending.
Date: 2026-12-10. Baseline: 334d2b1 (R5.1).

## Change

The old queue limited roots per idle callback but scanRoot traversed and applied every text node synchronously. R6.1 keeps the original stable snapshot of eligible text nodes and divides application into resumable slices, targeting 8 ms and at most 64 processed nodes per slice. Shadow host inspection is also divided after the initial selector query. Pending jobs are invalidated on settings reload, and diagnostic queue length includes an active continuation. No change to classification heuristics or permissions.

## Evidence

Windows, Playwright-managed Chromium revision 1243, isolated temporary profiles, loopback synthetic fixtures, no real browsing data. Two repetitions per size and per extension state, alternating order, 8 runs for each build.

| Metric (maximum of two repeats) | Baseline | Candidate |
| --- | ---: | ---: |
| 800 paragraphs: longest scan / slice | 82.4 ms | 9.8 ms |
| 3000 paragraphs: longest scan / slice | 293.4 ms | 19.9 ms |
| 800 paragraphs: max 50 ms timer gap | 166 ms | 87.4 ms |
| 3000 paragraphs: max 50 ms timer gap | 399.8 ms | 165.3 ms |
| 3000 paragraphs: applied | 3000 | 3000 |
| 3000 paragraphs: Japanese / Simplified Chinese | 1500 / 1500 | 1500 / 1500 |
| Safe-mode generated wrappers | 0 | 0 |

Worst per-scan/slice reduction: 88.1% (800) and 93.2% (3000). The diagnostic metric now measures slices rather than whole-root jobs; independent timer gaps support reduced blocking, but long tasks still occur in the 3000-paragraph scene. The mean total scan work at 3000 paragraphs was 270.85 ms vs 265.8 ms, while measured trial elapsed time including settling was roughly 2.63 s vs 3.23 s. Responsiveness is prioritized over immediate completion. These are descriptive results, not statistical guarantees.

Validated: npm run check, npm test (42 existing tests), npm run docs:check, build.py, R3 mutation regression (4 checks), R3 shadow lifecycle (14 checks including actual platform fonts), R5 adversarial (7 checks including actual font), R6 active-scan lifecycle (5 checks; 6000 dynamic paragraphs, observed partial application, disabled and cleared, edited DOM and re-enabled, 6020/6020 covered with 3010/3010 languages, no wrappers/errors).

Raw evidence is local and ignored by Git per existing project policy:
- evidence/r6-performance/baseline.json
- evidence/r6-performance/candidate.json
- evidence/r6-performance/regression/
- evidence/r6-performance/scan-lifecycle.json

## Reproduce

Build with the project's existing Python environment. Run:
```
python scripts/build.py
python tests/e2e/r6_large_page_benchmark.py --output evidence/r6-performance/candidate.json --chromium <existing Chromium executable>
python tests/e2e/r6_scan_lifecycle.py --output evidence/r6-performance/scan-lifecycle.json --chromium <existing Chromium executable>
```

For an independent baseline, run the same benchmark script against a separately built worktree at 334d2b1. Existing R3/R5 tests accept CHROMIUM_PATH via the environment.

## Remaining risks

The initial TreeWalker snapshot and shadow query, cleanup, mutation deduplication, and individual expensive node operations remain synchronous. The 8 ms target is not a hard cap. Extremely large or rapidly replaced trees may still produce long tasks or delayed coverage; mutation churn, aggressive DOM-replacement mode under concurrent changes, and larger real-site cases need dedicated validation. Queue counters now include an active scan, and scanRuns/longestScanMs are slice-level rather than root-level; scanRoots remains the root count. Do not claim that this explains the original ChatGPT freeze without real-site reproduction. Chrome Stable native installation, toolbar interaction and independent visual checks remain unverified. No merge, push, or installation into the user's daily Chrome profile.
