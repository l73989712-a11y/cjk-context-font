# R6.3 resource-pressure candidate

Status: FUNCTIONAL CANDIDATE PASS; extreme-page throughput and hard resource limits remain OPEN.
Date: 2026-12-10. Baseline: e760cfa (R6.2).

## Implementation

- Split initial DOM discovery into at most 512 visited nodes per slice, using a removal-aware NodeIterator. Keep a text snapshot for subsequent application and release processed references individually.
- On observed removals, compact queued/deferred roots, cancel detached active roots, and prune detached character and mutation entries before draining.
- Use a 16 ms continuation timer while an active job or substantial backlog exists; retain idle scheduling for smaller workloads.
- Split cleanup loops with time/count checkpoints and serialize settings-triggered reloads; retain existing protection, recognition, and permissions.

## Experiment

Windows; existing Playwright Chromium 1243; temporary isolated profile; loopback synthetic fixtures. One run per build; results are descriptive. Raw data are local and ignored by existing Git policy.

| 20,000 paragraphs | R6.2 | R6.3 |
| --- | ---: | ---: |
| Correct coverage | 20000/20000 | 20000/20000 |
| Longest scan slice | 106.6 ms | 14.3 ms |
| Initial phase elapsed incl. settling | 74473.92 ms | 73944.00 ms |
| Initial max 50 ms timer gap | 283.8 ms | 248.9 ms |
| Initial observed long tasks | 612 | 630 |
| Disable max timer gap | 776.6 ms | 617.9 ms |
| Disable phase elapsed incl. settling | 2002.18 ms | 3717.02 ms |
| Marks remaining after disable | 0 | 0 |

Scan slice maximum improved 86.6%; end-to-end throughput did not meaningfully improve. Disable elapsed increased. Browser long tasks remain significant. Probe includes browser rendering and test harness work, not extension-exclusive CPU time. No claim of general speedup or causal attribution to original ChatGPT freeze.

## Transient backlog

Candidate: insert 12000 siblings into a settled empty container, observe backlog, remove that container, add 200 retained paragraphs. Peak 12000, observed pending 11457, detached pending pruned 11265, final pending zero, 220/220 surviving paragraphs applied, no wrappers/errors/drops. Removal-to-settle phase 1335.26 ms. DOM counters: 89 before, 24091 during backlog, 490 after removal and explicit GC. JS used heap 1986036 / 3948640 / 2141012 bytes at those samples; embedder used heap 5041296 / 49123032 / 2055656 bytes. These are renderer-level counters; a single post-GC sample is not a leak or sustained memory proof.

The original baseline transient setup coalesced the parent and children, so the expected >1000 queue observation timed out. Updated fixture waits for the empty parent to settle. A separate baseline transient rerun was blocked by the tool, so no comparative transient speed or memory improvement is claimed. Candidate passed all five functional checks.

## Regression and reproducibility

Existing 42 unit tests, syntax and build passed. Existing browser checks: R3 mutation 4, shadow lifecycle 14, R5 adversarial 7, R6.1 lifecycle 5, R6.2 dynamic burst 6; all passed. With R6.3 five resource checks, 83 heterogeneous test/check items passed. R6.2 burst correctness preserved; timings differ and no general speedup is inferred.

```
python scripts/build.py
python tests/e2e/r6_resource_pressure.py --output evidence/r6-performance/r63-candidate.json --chromium <existing Chromium executable>
```
Optional --only-transient skips large page. Baseline large metrics: evidence/r6-performance/r63-baseline.json (overall incomplete due transient setup); candidate r63-candidate.json; regression r63-regression/.

## Remaining issues

The ready queue cap is not a global live backlog bound. Pruning, shared character timer flush, shadow querySelectorAll snapshots and portions of cleanup remain synchronous; no strict latency cap. Sustained live-node production, repeated churn and memory trend, concurrent aggressive DOM replacements, and rapidly changing settings during cleanup need further tests. The staged iterator collects a snapshot before applying; this retains O(n) references during discovery and does not guarantee bounded space for arbitrary pages. Large initial elapsed and long-task count suggest the next step should profile layout/style invalidation, batching reads and writes, and diagnostics/harness overhead rather than tune timer constants blindly. Real websites, native Chrome Stable install and independent visual verification remain pending. No push, merge or daily Chrome installation.
