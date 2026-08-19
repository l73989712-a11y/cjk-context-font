# CJK Context Font 1.0.0

[中文说明](README.md)

A Chromium Manifest V3 extension that selects local fonts for Simplified Chinese, Traditional Chinese, Japanese, and Korean according to local language context.

- Fully local classification with no telemetry, advertising, or remote code.
- Stable DOM mode is enabled by default; page text nodes are not split or replaced.
- Supports dynamic pages, personal dictionaries, site element rules, and site-level language defaults.
- Skips `ruby`, `rt`, `rp`, and generated katakana annotation regions.
- Provides an explainable classification workbench, live font preview, configuration backup, and page diagnostics.

## Installation

1. Download the formal `cjk-context-font-1.0.0-chromium.zip` package from GitHub Releases.
2. Extract it completely.
3. Open `chrome://extensions` and enable Developer mode.
4. Choose **Load unpacked**.
5. Select the extracted directory that directly contains `manifest.json`.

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

`npm run package` writes only `dist/cjk-context-font-1.0.0-chromium.zip` and `dist/cjk-context-font-1.0.0-source.zip`.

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
