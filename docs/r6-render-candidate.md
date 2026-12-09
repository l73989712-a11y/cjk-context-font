# R6.4 rendering pipeline candidate

Date: 2026-12-10. Base: c1a8c15 (R6.3).
Status: CANDIDATE PASS — rendering comparison and regression gates passed.

## Change
Pre-read original serif/sans-serif styles for a bounded batch of simple leaf text nodes in safe DOM mode, before per-node classification writes. Stop prefetch at complex parents; retain existing sequential behavior in aggressive replacement mode. Reuse the existing weak serif cache. No classification rule or permissions change.

## Method
Windows, existing Playwright Chromium 1243, loopback fixture, isolated profiles, CDP Performance.getMetrics. Separate extension-off and extension-on runs per build; one run per configuration. Completion polling every 500 ms using diagnostic snapshot; timing includes navigation and polling. 20k baseline built in independent detached worktree at c1a8c15. Raw evidence in evidence/r6-performance/ (ignored by Git).

| Enabled metric | 8000 base | 8000 candidate | 20000 base | 20000 candidate |
| --- | ---: | ---: | ---: | ---: |
| RecalcStyleCount | 4020 | 129 | 10303 | 321 |
| RecalcStyleDuration (s) | .562363 | .150453 | 4.365156 | .548637 |
| LayoutCount | 135 | 127 | 694 | 319 |
| LayoutDuration (s) | 1.491988 | 1.201204 | 17.063948 | 7.423138 |
| TaskDuration (s) | 6.083819 | 5.029544 | 72.135631 | 30.392664 |
| Settle (s) | 7.72359 | 6.52747 | 74.92171 | 33.59340 |
| Max 50ms timer gap (ms) | 274.2 | 282.3 | 211.1 | 384.1 |
| Applied | 8000 | 8000 | 20000 | 20000 |

8k off base: 1 style recalculation, 1 layout, task .255413s. 20k off base: 7 style recalculations, 6 layouts, task .749786s. All enabled runs exact half Japanese and half Simplified Chinese, zero wrappers. 20k settle improvement 55.2%, style recalc count reduction 96.9%. Max timer gap worsened in these single runs; cannot claim universal responsiveness improvement. CDP metrics are renderer-wide, not extension-exclusive. Comparison supports reducing style-read/write interleaving. No statistical guarantee.

Mixed 320 leaf regression: 6/6, serif/sans inheritance, complex and protected, dynamic language switch, original style restoration, reenable, no wrappers. Existing 42 unit tests/check/build passed. R3 mutation (4), shadow (14), R5 adversarial (7), R6.1 lifecycle (5), R6.2 burst (6), R6.3 transient-only (3) passed. Two rendering profile runs (8000 and 20000) passed. Large disable phase was not repeated for R6.4.

## Reproduce
```
python scripts/build.py
python tests/e2e/r6_render_profile.py --size 20000 --output evidence/r6-performance/r64-large-candidate.json --chromium <existing Chromium executable>
python tests/e2e/r6_style_batch_regression.py --output evidence/r6-performance/r64-style-regression.json --chromium <existing Chromium executable>
```

Evidence: r64-baseline.json, r64-candidate.json, r64-large-baseline.json, r64-large-candidate.json, r64-style-regression.json, r64-regression/.

## Limits
Prefetch can alter timing of style observation on pages whose sibling selectors react to extension-added markers or whose styles change while jobs are pending; mixed inheritance fixture does not cover arbitrary CSS. Complex/unsafe mode still sequential. Real sites and actual native Chrome Stable visuals remain pending. 20k still 33.6s; no global resource cap; dynamic same-language writes and sustained churn are separate optimization targets. No push/merge/daily browser install.
