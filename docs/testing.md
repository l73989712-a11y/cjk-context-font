# Testing

- `npm test`: pure classification, corpus, cache and adapter unit tests.
- `npm run test:e2e`: injects the built runtime into a Chromium page and stress-tests dynamic DOM behavior.
- `npm run test:extension`: loads the actual unpacked extension in a persistent Chromium profile.
- `npm run benchmark`: exercises 60,000 classifications and verifies warm-cache behavior.
- `npm run release:check`: verifies conservative defaults and ruby protection.
- `npm run docs:check`: verifies local Markdown links, the single changelog heading, and version consistency.
- `npm run test:package`: verifies ZIP structure, exclusions, names, and repeatable SHA-256 values.

The CI workflow runs all checks. The E2E tests require the Python Playwright package and a Chromium installation; the extension-loading test is headed and uses Xvfb on Linux CI.
