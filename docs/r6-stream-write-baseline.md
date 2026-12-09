# R6.5 streaming writes / churn baseline

Date: 2026-12-10. Baseline: e33e9d6 (R6.4).
Status: BASELINE PASS; optimization not implemented.

Isolated Chromium 1243, 80 retained paragraphs, 8 same-language text update rounds. A page MutationObserver recorded extension-related attributes after initial classification. Class records: 3840; language/reason/confidence/evidence: 1280 each; applied: 640. Total records: 9600. This establishes repeated attribute mutations, not necessarily equivalent numbers of layout calculations.

Repeated transient DOM: 12 rounds adding 1800 paragraphs and removing their parent after 180 ms, then settling. All rounds returned to 329 DOM nodes, 80/80 retained applied, zero pending queues, no errors/drops. Explicit GC before each resource sample. JS heap used: 2026388 bytes (cycle 1), 2624428 (cycle 2), 2712708 (cycle 12). No monotonically expanding DOM count, but JS heap grew; finite sample, renderer-level measurements, no leak-free conclusion. Need longer churn and memory attribution before claiming hard resource limits.

Test four checks PASS. Raw evidence evidence/r6-performance/r65-baseline.json. Script tests/e2e/r6_stream_write_churn.py.

Proposed next step: idempotent classification writes, preserve existing site-authored lang ownership, extension metadata, manual overrides and stale-style cleanup; compare same test with candidate. Source edit was blocked by tool safety check; source remains unchanged. Do not treat this baseline as an implemented optimization. No merge, push or daily browser installation.
