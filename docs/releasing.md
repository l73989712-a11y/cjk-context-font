# Releasing

1. Update the same `X.Y.Z` version in `package.json` and `src/manifest.json`.
2. Update `CHANGELOG.md` and run `npm run check`, `npm run docs:check`, `npm test`, `npm run release:check`, and `npm run benchmark`.
3. Run the E2E tests with the documented Playwright/Chromium environment.
4. Run `npm run build`, `npm run test:package`, and inspect the two formal ZIPs under `dist/`.
5. Review the final diff, privacy and permissions. Development branches can be pushed before release gates pass.
6. Create and push the intended tag such as `vX.Y.Z` only when the release is approved.

The `Release` workflow reruns the release gates and creates a GitHub Release with only the Chromium and source ZIP files.

Never upload a source ZIP as the repository contents. The repository should contain the extracted source tree; ZIP files belong in Releases or CI artifacts.
