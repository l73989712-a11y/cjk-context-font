# R5 release candidate gates

Status: candidate preparation only; do not tag, push, or publish until mandatory release gates are satisfied.

Production baseline: R3 `2ac7cc5`, R4 `d0dc2b4`. R5 integrates the original popup fix in a separate worktree; the original files stay untouched. Wait for openOptionsPage success before closing; a rejection leaves the popup open and retryable.

## Reproducible checks

```powershell
npm run check
npm run docs:check
npm test
npm run release:check
npm run benchmark
npm run build
npm run test:package
python tests/e2e/r5_popup_smoke.py --output evidence/r5/popup-new
```

Use the existing Playwright environment and set CHROMIUM_PATH as in R4. The popup smoke uses a disposable script-created extension window, not the toolbar action. Test output is evidence, not a substitute for a reviewer.

## Mandatory gates before publication

- Independent review of R3, R4 and R5, including actual diffs, test negatives and evidence provenance.
- Chrome Stable: supported unpacked installation in a disposable profile, actual extension runtime, popup toolbar interaction, representative font and DOM tests. Do not disable browser protections or reuse daily profiles.
- Review the integrated popup changes and preserve original worktree.
- Inspect local candidate ZIPs, record SHA-256 and exact source commit; confirm package reproducibility and permissions/privacy.
- Explicit release authorization.

Known limits: no mobile OS or cross-machine certification, bounded public-page observations, default open Shadow DOM opt-in, Niconico earlier intermittent zero coverage not explained. Do not claim universal font correctness. R4 evidence remains in its separate worktree.
