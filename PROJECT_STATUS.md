# Project status

Updated 2026-12-10. The current branch and `git log` are the authoritative source for the exact revision. Version 1.0.0 is a development candidate, not a claim of a completed release.

## Working baseline

The history through R7.3 contains dynamic-page and large-document work, Bilibili search handling and opt-in open Shadow DOM discovery. `npm run package` produces local installable Chromium and source ZIPs. Other historical worktrees and local ignored evidence may contain valuable work; inspect them before cleanup. A local baseline backup was made outside this worktree on 2026-12-10.

This batch avoids redundant unchanged classification writes on streaming pages, makes packaging preserve unrelated ZIPs and exclude untracked files, and corrects development installation guidance. The source ZIP uses the working-tree content of Git-tracked/staged paths, not necessarily the committed content. Inspect it before sharing.

## Verification and next work

- Automated unit and package tests, Chromium/Edge font fixtures, and selected dynamic, shadow-root, settings and restoration regressions have been exercised locally. See the current development session and local `evidence/current-baseline/` for exact results; evidence is ignored by Git.
- Google Chrome Stable did not load the unpacked extension through the automated launch flags. A separate isolated supported-UI attempt did not establish ownership of the native folder chooser, so installation and toolbar use remain unverified. Do not treat a blocked attempt as a product incompatibility or a pass.
- The streaming workload reduced redundant attributes in one controlled run; continue checking language changes, manual rules, optional `lang` writes, real AI conversation pages, sustained load and visual outcomes. The ready-queue limit is not a bound on total pending work.
- Before release, independently review the final changes, verify the supported Chrome installation and actual UI, inspect reproducible packages and document remaining limitations. No browser-store submission without separate authorization.

Start with `npm run check`, `npm run docs:check`, `npm test`, `npm run release:check`, `npm run test:package`; browser tests require Python Playwright, an existing Chromium and an isolated profile. See `docs/testing.md` for examples.
