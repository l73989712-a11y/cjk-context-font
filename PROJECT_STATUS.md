# Project status

Updated 2026-12-10. `main` is synchronized at v1.3.2 (`git log` is authoritative).

## Working baseline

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
- Formal archives in `dist/`: `cjk-context-font-1.3.2-chromium.zip` and `cjk-context-font-1.3.2-source.zip`.

## Completed verification (2026-12-10, v1.3.2)

- **Static / docs / release / package**: `npm run check`, `npm run docs:check`, `npm run release:check`, `npm run test:package` all PASS.
- **Unit**: 59/59 PASS (`npm test`), adding popup live-sync cases on top of the v1.3.1 font-probe and dictionary-path coverage.
- **Real-browser E2E (Chromium 1243, Playwright)**:
  - `v11_ui_features.py` — 14/14 PASS, `manual_corrections.py` — 16/16 PASS on the 1.3.2 build.
  - `test_extension.py` — core DOM/dynamic regression PASS (`processed: 817`, no wrappers).
  - `r7_bilibili_highlight.py` — 9/9 PASS (search highlight contract).
  - `r4_chrome_ui_smoke.py` — real Chrome Stable "Load unpacked" PASS, `Noto Sans JP` / `Microsoft YaHei UI` actually applied.
- **Live sampling (`r8_live_sample_probe.py`, 2026-12-10)**:
  - Bilibili search (ja keyword): 515 elements applied — ja 16 / zh-Hans 498 / zh-Hant 1; pure-Han false-positive candidates 0; ja samples all contain kana.
  - Bilibili video page: 94 applied — ja 1 / zh-Hans 93; false positives 0.
  - Niconico search: only a reduced page was served from this network; 21 of 29 candidates applied, fonts resolved to `Noto Sans JP` + `Meiryo`. Treated as weak evidence.
- **Large page (on/off, 2 repeats)**: 3000 paragraphs → applied 3000 (1500 ja / 1500 zh-Hans), longest scan 9.4–9.8 ms, worst timer gap 205–261 ms vs 118–171 ms with the extension off; 800 paragraphs → 8.0 ms slices, 118–153 ms gaps. Numbers recorded in `docs/performance.md`.
- **Remote**: tag `v1.3.2`, GitHub Release published with both ZIPs after green Test + Release workflows.

## Known limitations

- `test:r1:public` / `test:r2:public` remain manual opt-in; the live probe covers only Bilibili reliably from this network.
- The 3000-paragraph page still shows a one-off 50–90 ms gap above the extension-off baseline; it comes from applying classes to thousands of nodes at once, not from classification, and has no fix in this release.
- Site adapters beyond Bilibili/Niconico were not re-sampled this round.

## Multi-agent handoff notes

- On WSL accessing this Windows worktree, pass `</dev/null` when invoking `git.exe`, `node.exe`, `python.exe`, `gh.exe`, or `powershell.exe` so WSL interop does not block on stdin.
- Playwright + Chromium for E2E tests: `D:\My_Project_WithAI\CJK\cjk-context-font-r1\.tmp-r1-venv\Scripts\python.exe` and `%LOCALAPPDATA%\ms-playwright\chromium-1243\chrome-win64\chrome.exe`.
- **Windows/PowerShell caveat**: never rewrite source files with `Set-Content`/`Out-File` in PowerShell 5.1 — it defaults to ANSI and adds a BOM, which corrupts Chinese text and breaks `build.py`. Use `[System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))`.
- **CI runner pin**: both workflows run on `ubuntu-24.04`. `ubuntu-latest` silently moved to 26.04 where `playwright install --with-deps` cannot find `fonts-unifont`, `xfonts-*`, `fonts-wqy-zenhei`, `fonts-ipafont-gothic`; the install step now falls back to a browser-only install instead of failing the job.
- Legacy worktrees (`r1`, `r2`, `r3`, `r4`, `r5`, `r5-review`, `repo`, `r64-baseline`) kept untouched; `r1` hosts the Playwright venv.
- No Chrome Web Store submission without separate user authorization.