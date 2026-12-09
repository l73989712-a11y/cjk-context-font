# R6.6 settings storm / replacement lifecycle candidate

Date: 2026-12-10. Baseline: 65abb5d (R6.4 implementation and R6.5 baseline).
Status: CANDIDATE PASS — 42 existing unit tests, 42 existing browser checks and 7 new targeted checks passed. Syntax and build passed.

## Change

Replace the serial one-request-per-reload chain with a single active task and merged pending options. Each pass waits 80 ms to batch nearby requests, reads the latest configuration, and performs cleanup. If a newer request arrives during cleanup, do not start an already superseded scan. Preserve removeManual requests by OR-merging pending options. Diagnostics count reloadRequests, reloadCoalesced, reloadPasses.

## Experiment

Isolated existing Playwright Chromium 1243, 2400 plain paragraphs, 40 mixed Japanese/Chinese paragraphs, one protected pre element. Initial safe mode, opt-in unsafe segmentation mode, 10 mixed paragraph replacements, 16 rapid setting changes (25 ms between storage calls) ending disabled, then safe mode reenable. One run per build; elapsed includes navigation or waits, as applicable.

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| Initial plain applied | 2400 | 2400 |
| Replacement wrappers | 80 | 80 |
| Wrappers after mixed replacements | 80 | 80 |
| Cleanup passes in storm | 16 | 5 |
| Storm-off elapsed (ms) | 2224.53 | 2287.55 |
| Marks/wrappers after off | 0/0 | 0/0 |
| Plain applied after safe reenable | 2400 | 2400 |
| Seven targeted checks | 7/7 | 7/7 |

Cleanup passes reduced 68.75%; no meaningful elapsed improvement in this run. Text preserved, protected pre unchanged, final off stable, safe mode reenabled without wrappers, no diagnostic errors or queue drops. These are synthetic functional and descriptive performance results, not production guarantees.

Evidence: evidence/r6-performance/r66-baseline.json, r66-candidate.json, r66-regression/.
Test: tests/e2e/r6_settings_storm.py.

## Limits

The 80 ms batching window adds latency to individual setting changes; frequent updates can still trigger repeated passes. Continuous never-ending setting changes and arbitrary live website mutation patterns are not covered. R6.5 redundant classification writes remain unresolved; its earlier source edit was blocked by the tool. R7 real-site/native Chrome and independent visual validation remain pending. No push/merge/daily Chrome installation.
