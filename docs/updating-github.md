# Updating the GitHub repository

## Recommended Git method

```bash
git fetch origin
git switch -c release/vX.Y.Z origin/main
npm run check
npm run docs:check
npm test
npm run release:check
npm run build
npm run test:package
git diff --check
git add README.md README.en.md SUPPORT.md docs scripts package.json .github
git commit -m "chore: prepare vX.Y.Z release"
git push --set-upstream origin release/vX.Y.Z
```

Do not upload either ZIP as a normal repository file. ZIP files belong in GitHub Releases or CI artifacts. Do not use a browser upload to overwrite an older source tree; review additions and deletions as a normal Git diff.
