# Release checklist

1. Set the same `X.Y.Z` version in `package.json` and `src/manifest.json`; review `CHANGELOG.md`.
2. Run `npm run check`, `npm run docs:check`, `npm test`, `npm run release:check`, and `npm run benchmark`.
3. Run `npm run build`, `npm run test:package`, and inspect both ZIP contents and deterministic hashes.
4. Run both Playwright E2E tests when Chromium and Playwright are available.
5. Load the unpacked build in Chrome on Windows and verify popup/options, dynamic DOM, ruby protection, and representative sites.
6. Recheck privacy, permissions, manifest matches, and that the package contains no source, test, cache, or profile files.
7. Confirm the two formal ZIP names and that no parent-directory convenience copies were created.
8. Review the final diff and `git diff --check`; only then commit, create the intended `vX.Y.Z` tag, and publish a Release.

Development branches may be pushed before these release gates are complete. Do not create a release tag or publish a Release until the applicable gates pass. The current candidate additionally requires independent review and Chrome Stable runtime verification; Chromium/Edge automation does not satisfy the Chrome-specific gate.
