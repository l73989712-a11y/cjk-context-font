# R3 remote evidence tools

Run from R3 worktree, using Python with Playwright installed and the known Chromium executable:
```powershell
$env:CHROMIUM_PATH = "$env:LOCALAPPDATA\ms-playwright\chromium-1243\chrome-win64\chrome.exe"
python tests/e2e/r3_quality_gate_test.py
python tests/e2e/r2_quality_harness.py --local --output evidence/r3/local-new
python tests/e2e/r3_mutation_regression.py --output evidence/r3/mutation-new
python tests/e2e/r3_font_comparison.py --output evidence/r3/font-comparison-new
python tests/e2e/r3_shadow_lifecycle.py --output evidence/r3/shadow-lifecycle-new
python tests/e2e/r3_performance_smoke.py --output evidence/r3/performance-new
python tests/e2e/r3_bilibili_shadow_probe.py --output evidence/r3/bili-shadow-new
python tests/e2e/r3_site_evidence.py --only niconico-search youtube-watch bilibili-video --output evidence/r3/sites-new
```

The comparison reads the R2 sibling worktree's built extension; source/build hashes (normalized CRLF) and baseline HEAD are checked. It does not rebuild R2. Build R3 before running. The three contexts are disposable and use the same fixture and viewport. The CDP family result is an element-level aggregate, not a glyph-to-character mapping. Mixed-script font evidence does not establish per-character correctness.

The R3 local gate's top-level status and exit code describe **deterministic machine gates** (including screenshot capture/comparability); `quality.overall` stays PARTIAL and `statuses.L4` UNKNOWN until visual quality is reviewed. Exact first-family and all positive-glyph family checks apply to controlled fixtures; actual mixed-script public pages require independent truth. The updated local harness and new R3 probes request Chromium sandboxing and do not pass --no-sandbox. This is tested on the local Windows environment only; legacy R1 and old local E2E launchers are unchanged.

The site probe records the full bounded light-DOM candidate inventory (up to 1800 nodes, explicit truncation), direct/inherited marker counts, computed CSS, exclusion and visibility, stratified CDP observations, and a queue-settle trace. These are not accuracy metrics. Queue-empty is not whole-page quiescence. A public OBSERVED means evidence was acquired, not product PASS. Diagnostics and rescans use existing messages in the isolated extension service worker; no new public endpoint. Compare matched same text/path/index only; changing content is not improvement. The comment probe distinguishes document and open-shadow selectors and counts rendered CJK within scoped components; Bilibili component samples may include labels/usernames, not all comment body. Closed shadow roots are not inspected. No login, no personal profile, no bypass. Only one bounded pass per selected case.

The shadow lifecycle fixture tests nested open roots, protected hosts, late hosts, Japanese/Chinese/Korean CDP fonts, opt-out and global-disable restoration, and dynamic changes after disabling. Default `processOpenShadowRoots: false` is unchanged. The Bilibili opt-in probe uses a disposable profile, waits once for comment readiness, and compares exact text/path matches only. Missing comment components or no paired observations are incomplete evidence, not product failures. The performance smoke runs three interleaved trials per build with 120 nodes and predeclared generous guardrails; it is not a statistical benchmark or whole-site performance claim.

Evidence directories are ignored by Git; preserve prior runs and select a fresh output path. 
