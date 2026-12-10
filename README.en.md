# CJK Context Font 1.3.3

[中文说明](README.md)

A Chromium Manifest V3 extension that selects local fonts for Simplified Chinese, Traditional Chinese, Japanese, and Korean according to local language context.

- Fully local classification with no telemetry, advertising, or remote code.
- Stable DOM mode is enabled by default; page text nodes are not split or replaced.
- Supports dynamic pages, personal dictionaries, site element rules, and site-level language defaults.
- Skips `ruby`, `rt`, `rp`, and generated katakana annotation regions.
- Provides an explainable classification workbench, live font preview, configuration backup, and page diagnostics.

## Installation

**Load directly from a source checkout (easiest for development):** run `npm run build` (or `npm run package`), enable Developer mode in `chrome://extensions`, choose **Load unpacked**, and select the repository's `dist/chromium` directory. After each rebuild, click the extension's reload button.

**From a release archive:**

1. Download `cjk-context-font-1.3.1-chromium.zip` from GitHub Releases, or build it locally with `npm run package`.
2. Extract it completely.
3. Open `chrome://extensions` and enable Developer mode.
4. Choose **Load unpacked**.
5. Select the extracted directory that directly contains `manifest.json`.

## Everyday use

- **Toolbar popup:** global/site toggles, site default for pure-Han text, per-language summary of the current page, a warning when a configured font is missing locally, and quick personal-dictionary entry.
- **Context menu:** temporarily set or remember an element's language, add to global/site dictionary, and **inspect the current text's classification** (language, confidence, reason, and the locally matched font).
- **Shortcut** `Alt+Shift+C`: toggle the extension for the current site (customizable at `chrome://extensions/shortcuts`).
- **Options page:** one-click font presets with installed-font detection, filterable/editable dictionary and site rules, classification workbench, and full backup/restore.
- **Embedded content:** text inside iframes (comment widgets, players) is classified the same way, so mixed-script comment sections are no longer half-processed.

## Limits and safety

The extension analyzes text, context, headings, `lang`, personal dictionaries, and site rules locally. A short string containing only shared Han characters may not have enough evidence for a reliable decision; personal dictionaries and site rules are the supported correction mechanisms. The default stable DOM mode does not rewrite text nodes, and uncertain text may remain unprocessed.

## Development

```bash
npm run check
npm run docs:check
npm test
npm run build
npm run test:e2e
npm run test:extension
npm run benchmark
npm run release:check
npm run test:package
npm run package
```

`npm run package` writes the runtime and source ZIPs in `dist/` without deleting other ZIPs. The source archive includes only Git-tracked or staged files, using their working-tree contents; add new source files to Git before packaging. Inspect the archives before release.

- [Architecture](docs/architecture.md)
- [Detection model](docs/detection.md)
- [Performance](docs/performance.md)
- [Testing](docs/testing.md)
- [Permissions](docs/permissions.md)
- [Release checklist](docs/release-checklist.md)
- [Store listing draft](docs/store-listing.md)
- [Privacy policy](PRIVACY.md)
- [Support](SUPPORT.md)

## License

MIT License. See [LICENSE](LICENSE).
