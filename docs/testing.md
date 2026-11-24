# Testing

- `npm test`: pure classification, corpus, cache and adapter unit tests.
- `npm run test:e2e`: injects the built runtime into a Chromium page and stress-tests dynamic DOM behavior.
- `npm run test:extension`: loads the actual unpacked extension in a persistent Chromium profile.
- `npm run test:r1:local`: runs the R1 harness against the local deterministic fixture and records DOM, CSS, CDP font, console, and screenshot evidence.
- `npm run test:r1:public`: runs the bounded public-site smoke cases; use only in an isolated profile and classify network or site blocking separately from extension failures.
- `npm run benchmark`: exercises 60,000 classifications and verifies warm-cache behavior.
- `npm run release:check`: verifies conservative defaults and ruby protection.
- `npm run docs:check`: verifies local Markdown links, the single changelog heading, and version consistency.
- `npm run test:package`: verifies ZIP structure, exclusions, names, and repeatable SHA-256 values.

The CI workflow runs all checks. The E2E tests require the Python Playwright package and a Chromium installation; the extension-loading test is headed and uses Xvfb on Linux CI.

## R1 harness

`tests/e2e/r1_harness.py` launches the unpacked extension in a temporary persistent profile. Set `CHROMIUM_PATH` to the desired Chromium executable. The harness writes `summary.json`, `browser.json`, screenshots, and raw page events under the selected evidence directory. The local fixture adds the `cjkcf_test` query so the content script exposes counters through a test-only loopback diagnostic attribute; public pages never receive that bridge.

The CDP layer uses `CSS.getPlatformFontsForNode` when the browser supports it. A screenshot failure is recorded as `visualEvidence=BLOCKED` while preserving the page navigation, DOM, CSS, and platform-font result. Public cases are bounded and do not log in, bypass access controls, or reuse a daily browser profile.
