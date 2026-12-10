# Performance

## Classification cache

`text-engine.js` uses a 2,048-entry LRU cache. A key includes the text, classification context and a revision number. Settings, dictionaries or site rules increment the revision and clear the cache.

The cache stores no DOM nodes. Entries for text longer than 640 characters are not cached.

## Dynamic pages

Mutation records are coalesced before scanning. Each site adapter can choose conservative delay values; Bilibili and ChatGPT use longer windows than static pages. The ready queue is bounded, with excess work retained in a deferred queue; total pending work is not strictly bounded. Detached nodes are pruned or ignored.

## Large-page measurements

`tests/e2e/r6_large_page_benchmark.py` renders synthetic static pages in isolated
profiles and records the longest extension scan slice plus the worst 50 ms timer
gap. One measurement on 2026-12-10 (Chromium 1243, 2 repeats, v1.3.1 build):

| Case | Extension off | Extension on |
| --- | --- | --- |
| 800 paragraphs: max timer gap | 71.6–112.3 ms | 118.1–153.1 ms |
| 800 paragraphs: longest scan | — | 8.0 ms |
| 3000 paragraphs: max timer gap | 118.5–170.8 ms | 205.3–261.3 ms |
| 3000 paragraphs: longest scan | — | 9.4–9.8 ms |
| 3000 paragraphs: applied | 0 | 3000 (1500 ja / 1500 zh-Hans) |

A single scan slice stays under 10 ms; the remaining one-off gap at first paint
comes from applying classes to thousands of nodes at once, not from
classification. Treat these as descriptive numbers on one machine, not a target.

## Diagnostics

The popup and optional overlay expose counts and timings, not webpage text. Useful values include cache hit rate, mutation rate, queue peak, average scan time and longest scan.

Run the non-gating benchmark with:

```bash
npm run benchmark
```

Benchmark timings vary by machine, so CI verifies correctness and cache behavior rather than enforcing a fragile millisecond target.
