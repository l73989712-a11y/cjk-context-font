# Project status

Updated 2026-12-12. `main` is synchronized at v1.9.0 (`git log` is authoritative).

## Development: cross-origin frame site controls

On `codex/iframe-site-controls`, a frame obtains its actual top-level hostname through the extension service worker and the top-frame content script. The global switch, top-site switch and frame-host switch must all permit processing. Frames remain inactive and retry with backoff if the top host cannot be identified; the frame's own dictionary, rules and default language still use its own host. `tests/e2e/iframe_site_controls.py` covers two loopback hostnames, site/global toggles, reload and an unrelated tab. These changes are development work; see Git history and CI for their integration status.

## Working baseline

- **v1.9.0** (safe parent styling around `<ruby>` / Katakana Terminator annotations):
  - **Ruby-host safe parent styling**: `classifySafeDomContainer` now allows non-structural text containers that hold direct CJK text alongside inline `<ruby>`/`<rt>`/`<rp>`/`<rb>` annotations (such as YouTube/Niconico Japanese titles annotated by Katakana Terminator) to receive the appropriate language font class on the outer container, while ignoring `<rt>`/`<rp>` during text extraction and never mutating or marking any `<ruby>`/`<rt>`/`<rp>` DOM node. Standalone `<ruby>` elements remain untouched.
  - Verified: 65/65 unit tests, `test_extension.py`, `test_loaded_extension.py`, `manual_corrections.py` 20/20, `r4_browser_matrix.py` (Chromium 32/32 & Edge 32/32), `r4_chrome_ui_smoke.py` (real Chrome Stable) PASS.
- **v1.8.1** (user-feedback fixes: Bilibili search suggestions & accurate inspect diagnostics):
  - **Bilibili search suggestion & keyword highlight fix**: `SiteAdapters.isSearchHighlight` now supports `em.suggest_high_light` across `*.bilibili.com`, and `classifySafeDomContainer` allows neutral fallback Han runs (up to 4 chars, or up to 8 inside a search highlight, e.g. `<em>日本語</em>を話そう`) inside strong Japanese containers.
  - **Accurate right-click inspect diagnostics**: `inspectAtContext` now checks applied descendants (fixing YouTube outer `<a>`/`<h3>` right-clicks) and reports the real reason + snippet when unstyled (`ruby`/katakana-script child, nested inline elements, conflicting multi-line languages, or pure-Han insufficient evidence).
  - Verified: 65/65 unit tests, `manual_corrections.py` 19/19, `mixed_line_regression.py` 10/10, `r4_chrome_ui_smoke.py` (real Chrome Stable) PASS.
- **v1.8.0** (Traditional lone-`の` guard + unsaved-tab protection + import counts):
  - **Traditional Chinese decorative `の` guard**: `core.js` now handles lone decorative `の` in Traditional Chinese (`台灣旅行の心得`, `瀏覽器の教學指南`) via `lone-kana-traditional-han`, adds `灣` to `TRADITIONAL_HINTS`, and guards both SC/TC lone-kana branches against Japanese kokuji/Shinjitai and conflicting phrase dominance.
  - **Options UX safety**: `beforeunload` warning when sync settings have unsaved changes, plus explicit imported counts for rules, dictionary entries, and site configs on both `importRules` and `importBackup`.
  - Verified: 65/65 unit tests, `v11_ui_features.py` 18/18, `manual_corrections.py` 17/17, `r4_chrome_ui_smoke.py` (real Chrome Stable) PASS.
- **v1.7.0** (toolbar status badge + Playground quick-fix + TW/HK Traditional phrases):
  - **Zero-permission toolbar badge**: `background.js` + top-frame `content.js` (`CJKCF_UPDATE_BADGE` via `sender.tab.id`) shows muted `OFF` when globally disabled, amber `暂停` when paused on the active site, and clears when active.
  - **Playground quick-add-to-dictionary**: `#playgroundAddToDictionary` in `options.html` lets users turn any tested phrase into a personal dictionary entry in one click and re-runs classification immediately.
  - **TW/HK Traditional web phrases**: +32 non-Japanese-overlapping Traditional Chinese phrases in `core.js` (`台灣`, `軟體`, `網路`, `瀏覽器`, `貼文`, `懶人包`, `開箱`, etc.).
  - Verified: 64/64 unit tests, `v11_ui_features.py` 18/18, `manual_corrections.py` 17/17, `r4_chrome_ui_smoke.py` (real Chrome Stable) PASS.
- **v1.6.0** (DOM hot-path perf + custom glyph preview + inline site-config editor):
  - **Large-page DOM hot-path optimization**: `applyClassification` skips redundant `clearAppliedElement` writes on fresh unstyled elements (~10 fewer DOM mutations per first-time node), and `closestAcrossShadowRoots` fast-paths direct `element.closest` on normal documents.
  - **Custom glyph comparison preview**: `#customPreviewText` in `options.html` updates all 8 CJK font preview cards simultaneously with user-typed characters (e.g. `直 骨 角 刃 誤 門 曜 邊 氣`) and restores default sentences when cleared.
  - **Site-preference add & inline editor**: `#siteConfigsList` now supports adding hosts directly from Options and editing enabled/disabled + `defaultLanguage` inline without visiting each site.
  - Verified: 63/63 unit tests, `v11_ui_features.py` 17/17, `manual_corrections.py` 17/17, `mixed_line_regression.py` 10/10, `r4_chrome_ui_smoke.py` (real Chrome Stable) PASS.
- **v1.5.0** (popup clear-manual UX + dictionary copy + 4 new site adapters):
  - **Popup clear-all manual marks**: `CJKCF_GET_SITE_INFO` reports `manualCount`; popup reveals a contextual「清除本页临时标记 (N)」button only when temporary marks exist on the page, invoking `CJKCF_CLEAR_ALL_MANUAL` cleanly.
  - **Dictionary plain-text copy**: one-click「复制词表」in `options.html` (respects active filter) to pair with v1.4.0 bulk line import.
  - **4 new site adapters** (15 total): Reddit (`reddit.com`), Zhihu (`zhihu.com`), JP tech/writing (`zenn.dev`, `qiita.com`, `note.com`), and NAVER (`naver.com`).
  - Verified: 63/63 unit tests, `manual_corrections.py` 17/17, `v11_ui_features.py` 15/15, `r4_chrome_ui_smoke.py` (real Chrome Stable) PASS.
- **v1.4.0** (`<br>`-aware mixed-line safety + bulk dictionary UX):
  - **`<br>`-aware mixed-line conflict guard**: `classifySafeDomContainer` now treats `<br>` elements as logical line breaks before checking `hasConflictingStrongLines`, so `<p>JA<br>ZH</p>` stays unstyled and intact instead of forcing one wrong font, while same-language `<br>` blocks still get styled (`tests/e2e/mixed_line_regression.py` 10/10 PASS).
  - **Bulk personal dictionary import**: collapsible per-line batch import in `options.html` powered by pure `Config.parseBulkDictionaryLines` (NFKC normalization, deduplication, length/language sanitization, tested in unit + `v11_ui_features.py` 15/15 PASS).
  - **Shortcut discoverability & manual cleanup**: popup displays the `Alt+Shift+C` site-toggle shortcut hint, and `content.js` exposes `CJKCF_CLEAR_ALL_MANUAL` to cleanly unwrap/clear all temporary marks on a page.
- **v1.3.4** (iframe site controls + mixed-line safety):
  - **Top-level site controls in embedded frames**: disabling a top-level site now also disables and restores cross-origin iframes on that page; frame-level site toggles and global disable both apply cleanly, with backoff retry when the top host cannot be determined yet (`tests/e2e/iframe_site_controls.py` in CI).
  - **Mixed-line conflict guard in safe DOM mode**: when a single text node contains multiple lines with strong conflicting languages (e.g. a Japanese line and a Simplified Chinese line in one `<p>`), safe DOM mode leaves it unchanged instead of forcing a single wrong font, while preserving explicit `lang` attributes and manual overrides (`tests/e2e/mixed_line_regression.py` in CI).
  - **Live probe accuracy**: `tests/e2e/r8_live_sample_probe.py` detects HTTP errors and Cloudflare security challenge pages so challenge interstitials are not reported as valid target observations.
- **v1.3.3** (coverage + classification):
  - **iframes are processed**: the content script runs in every frame (`all_frames: true`), so embedded comment widgets and players get fonts too. Page-level queries target `frameId: 0`; subframes follow configuration through `storage.onChanged`; the developer overlay and the loopback test bridge stay top-frame only.
  - **Decorative kana fix**: a lone `の` inside an otherwise Simplified-Chinese sentence (`空城计の小曲`, `今天の天气不错…`) no longer flips the whole run to Japanese. New reason `lone-kana-simplified-han`, guarded by "no Japanese-only marks, ≤2 kana, Han-dominant, at least one Simplified-only character". `日本語の勉強` still classifies as Japanese.
  - **Wider live evidence** (2026-12-11, Chromium 1243): NHK news 509/509 ja; Cookpad 258/258 ja; Zenn 231/231 ja; NAVER 249/249 ko with `Noto Sans KR`; YouTube search 182 applied (UI zh-Hans with YaHei, ja titles with `Noto Sans JP`, Traditional titles zh-Hant); Bilibili video + comments 340 applied (ja 2, ko 2 — all correct: `初音ミク`, the language label `한국어`).
  - `tests/e2e/r8_live_sample_probe.py` gained `--scroll N` for lazy comment feeds plus a pure-Han sample pool and reason histogram; new `tests/e2e/r8_iframe_fonts.py` pins the iframe contract.
- **v1.3.2** (maintenance) adds:
  - Popup stays in sync while open: global enable, per-site enable and per-site default language follow shortcut/options writes instead of showing stale toggles.
  - `tests/e2e/r8_live_sample_probe.py`: bounded live-site sampling (per-language counts, minority samples, pure-Han false-positive candidates, screenshot, `SKIP` on blocked pages).
  - Fresh on/off large-page numbers in `docs/performance.md`.
- **v1.3.1** hardens v1.3.0 without changing recognition defaults:
  - Popup **font check**: when an applied language's configured family is missing locally, the popup says so (e.g. 「日文（Noto Sans JP）未检测到，正在回退系统字体」) instead of silently falling back.
  - Right-click **查看当前文字识别结果** now also reports the locally matched font, or states that the configured font is missing.
  - Font availability probing is shared through `core.js` (`parseFontFamilies`, `createFontProbe`, `createCanvasFontProbe`), used by options, popup and the in-page toast.
  - Popup quick-dictionary writes go through the background `CJKCF_SAVE_DICTIONARY_ENTRY` validator (length, language allow-list, host ownership); extension pages may register a site entry for the active tab while content-script host spoofing stays rejected.
  - Popup site preferences re-read storage before writing, so a stale popup no longer overwrites a hotkey toggle.
  - Site rules / site config / dictionary changes only trigger cleanup + full rescan when they affect the current site.
  - Deleting site rules only clears manual marks produced by those rules, not unrelated temporary marks.
- **v1.3.0** baseline: inspect toast, `Alt+Shift+C` site toggle, expanded Simplified-only (+65) and Traditional-only (`錄歷戶檔`) hints, 76 Japanese Shinjitai hints, cross-platform font presets, inline dictionary editing, counts/dirty badge, filters, live storage sync, sanitized rule imports, popup language summary & quick dictionary, 11 site adapters.
- Local ready-to-load unpacked extension directory: `D:\My_Project_WithAI\CJK\cjk-context-font-r6-performance\dist\chromium`.
- Formal archives in `dist/`: `cjk-context-font-1.9.0-chromium.zip` and `cjk-context-font-1.9.0-source.zip`.

## Completed verification (2026-12-11, v1.3.3)

- **Static / docs / release / package**: `npm run check`, `npm run docs:check`, `npm run release:check`, `npm run test:package` all PASS.
- **Unit**: 61/61 PASS (`npm test`).
- **Real-browser E2E (Chromium 1243, Playwright)**:
  - `v11_ui_features.py` — 14/14 PASS, `manual_corrections.py` — 16/16 PASS on the 1.3.3 build.
  - `test_extension.py` — core DOM/dynamic regression PASS (`processed: 817`, no wrappers).
  - `r8_iframe_fonts.py` — 8/8 PASS: Chinese parent, iframe child mixing ja/zh-Hans/ko; child classes, `Noto Sans JP` and top-frame state all correct.
- **Live sampling (`r8_live_sample_probe.py`)**: NHK 509 ja, Cookpad 258 ja, Zenn 231 ja, NAVER 249 ko (`Noto Sans KR`), YouTube 182 (ja 42 / zh-Hans 115 / zh-Hant 25, all matching real titles), Bilibili video with comments 340 (pure-Han false positives 0). Niconico still returns a reduced page from this network.
- **Remote**: tag `v1.3.3`, GitHub Release published with both ZIPs after green Test + Release workflows.

## Known limitations

- `test:r1:public` / `test:r2:public` remain manual opt-in; Niconico still serves a reduced page from this network.
- The 3000-paragraph page still shows a one-off 50–90 ms gap above the extension-off baseline; it comes from applying classes to thousands of nodes at once, not from classification, and has no fix in this release.
- Frames whose top-level page cannot run the extension cannot establish the top host and stay inactive; the extension retries with backoff.
- Site adapters beyond Bilibili/Niconico were not re-sampled this round.

## Multi-agent handoff notes

- On WSL accessing this Windows worktree, pass `</dev/null` when invoking `git.exe`, `node.exe`, `python.exe`, `gh.exe`, or `powershell.exe` so WSL interop does not block on stdin.
- Playwright + Chromium for E2E tests: `D:\My_Project_WithAI\CJK\cjk-context-font-r1\.tmp-r1-venv\Scripts\python.exe` and `%LOCALAPPDATA%\ms-playwright\chromium-1243\chrome-win64\chrome.exe`.
- **Windows/PowerShell caveat**: never rewrite source files with `Set-Content`/`Out-File` in PowerShell 5.1 — it defaults to ANSI and adds a BOM, which corrupts Chinese text and breaks `build.py`. Use `[System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))`.
- **CI runner pin**: both workflows run on `ubuntu-24.04`. `ubuntu-latest` silently moved to 26.04 where `playwright install --with-deps` cannot find `fonts-unifont`, `xfonts-*`, `fonts-wqy-zenhei`, `fonts-ipafont-gothic`; the install step now falls back to a browser-only install instead of failing the job.
- **Frame-mode gotcha for harnesses**: with `all_frames: true`, any `chrome.tabs.sendMessage` without `{ frameId: 0 }` may be answered by a subframe (e.g. YouTube's `accounts.google.com` iframe), which silently returns idle diagnostics and makes probes look broken. `r3_site_evidence.diagnostics` now pins `frameId: 0`; keep that in any new probe.
- Legacy worktrees (`r1`, `r2`, `r3`, `r4`, `r5`, `r5-review`, `repo`, `r64-baseline`) kept untouched; `r1` hosts the Playwright venv.
- No Chrome Web Store submission without separate user authorization.
