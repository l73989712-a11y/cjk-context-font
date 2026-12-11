# Testing

- `npm test`: pure classification, corpus, cache, adapter, font-probe and popup unit tests.
- `npm run test:e2e`: injects the built runtime into a Chromium page and stress-tests dynamic DOM behavior.
- `npm run test:extension`: loads the actual unpacked extension in a persistent Chromium profile.
- `npm run test:r1:local`: runs the R1 harness against the local deterministic fixture and records DOM, CSS, CDP font, console, and screenshot evidence.
- `npm run test:r1:public`: runs the bounded public-site smoke cases; use only in an isolated profile and classify network or site blocking separately from extension failures.
- `npm run benchmark`: exercises 60,000 classifications and verifies warm-cache behavior.
- `npm run release:check`: verifies conservative defaults and ruby protection.
- `npm run docs:check`: verifies local Markdown links, the single changelog heading, and version consistency.
- `npm run test:package`: verifies ZIP structure, exclusions, names, and repeatable SHA-256 values.

Additional real-browser suites (local Windows runs, isolated temporary profiles):

- `tests/e2e/manual_corrections.py --chromium <chrome.exe> --output <dir>`: context-menu corrections, selection wrap/unwrap, persistent site rules, dictionary save/remove, protected targets, inspect toast and the toggle-site command message.
- `tests/e2e/v11_ui_features.py --chromium <chrome.exe> --output <dir>`: options font presets, installed-font badges, dirty-state badge, dictionary add/inline edit/filter, sanitized rule import, live storage sync, popup language summary, popup missing-font warning and quick dictionary.
- `tests/e2e/conversation_soak.py --chromium <chrome.exe> --output <dir> --seconds 120`: synthetic streaming AI-conversation soak (queue drops, heap, actual fonts).
- `tests/e2e/r8_live_sample_probe.py --chromium <chrome.exe> --output <dir> [--preset bilibili-search|bilibili-video|niconico-search|youtube-search|nhk-news|cookpad-search|zenn|naver] [--scroll N]`: bounded live-site sample recording per-language counts, reason histogram, a pure-Han sample pool, minority-language samples and a screenshot; `--scroll` wheel-scrolls lazy comment feeds before collecting. Blocked pages or endless mutations report `SKIP` instead of failing.
- `tests/e2e/r8_iframe_fonts.py --chromium <chrome.exe> --output <dir>`: fixture with a Chinese parent page embedding a frame that mixes Japanese, Chinese and Korean comments; asserts classes, `Noto Sans JP` on the frame's Japanese text and unchanged top-frame state.
- `tests/e2e/iframe_site_controls.py --chromium <chrome.exe> --output <file>`: disposable profile and two loopback hostnames; verifies parent-site, frame-site and global controls, reload, a separate top-level page and unavailable top-frame handling. `--ci-no-sandbox` is reserved for isolated runners lacking browser sandbox support; local tests request the browser sandbox.
- `tests/e2e/mixed_line_regression.py --chromium <chrome.exe> --output <file>`: checks conflicting-language lines in a single node, live updates, authored language and manual overrides without altering the safe-mode DOM.
- `tests/e2e/r6_large_page_benchmark.py --chromium <chrome.exe> --output <dir>`: on/off large-page timing probe (see [performance](performance.md)).
- `tests/e2e/r4_chrome_ui_smoke.py --output <dir>`: Google Chrome Stable supported Developer-mode "Load unpacked" flow with actual platform-font verification.

The CI workflow runs all checks. The E2E tests require the Python Playwright package and a Chromium installation; the extension-loading test is headed and uses Xvfb on Linux CI.

## R1 harness

`tests/e2e/r1_harness.py` launches the unpacked extension in a temporary persistent profile. Set `CHROMIUM_PATH` to the desired Chromium executable. The harness writes `summary.json`, `browser.json`, screenshots, and raw page events under the selected evidence directory. The local fixture adds the `cjkcf_test` query so the content script exposes counters through a test-only loopback diagnostic attribute; public pages never receive that bridge.

The CDP layer uses `CSS.getPlatformFontsForNode` when the browser supports it. A screenshot failure is recorded as `visualEvidence=BLOCKED` while preserving the page navigation, DOM, CSS, and platform-font result. Public cases are bounded and do not log in, bypass access controls, or reuse a daily browser profile.
