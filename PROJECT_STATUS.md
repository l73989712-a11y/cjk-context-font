# Project status

Updated 2026-12-10. `main` is synchronized at v1.3.1 (`git log` is authoritative).

## Working baseline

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
- Formal archives in `dist/`: `cjk-context-font-1.3.1-chromium.zip` and `cjk-context-font-1.3.1-source.zip`.

## Completed verification (2026-12-10, v1.3.1)

- **Static / docs / release / package**: `npm run check`, `npm run docs:check`, `npm run release:check`, `npm run test:package` all PASS.
- **Unit**: 57/57 PASS (`npm test`), including new font-stack parsing, Canvas font-probe, popup font-check and dictionary-validation-path cases.
- **Real-browser E2E (Chromium 1243, Playwright)**:
  - `tests/e2e/test_extension.py` — core DOM/dynamic regression PASS (`processed: 817`, no wrappers).
  - `tests/e2e/manual_corrections.py` — 16/16 PASS (inspect toast now includes font status).
  - `tests/e2e/v11_ui_features.py` — 14/14 PASS (new popup missing-font warning check).
  - `tests/e2e/r4_chrome_ui_smoke.py` — real Chrome Stable "Load unpacked" PASS, isolated profile, `Noto Sans JP` for ja and `Microsoft YaHei UI` for zh-Hans actually applied.
  - Evidence: `evidence/v131/`.
- **Remote**: `fix/v1.3.1-review-hardening` pushed, `main` fast-forwarded, tag `v1.3.1` pushed, GitHub Release v1.3.1 published with both ZIPs; Test + Release workflows green.

## Known limitations

- Public-site probes were not re-run this round; `test:r1:public` / `test:r2:public` stay manual opt-in.
- The large-page benchmark run in this session reported the extension-off baseline only; v1.3.0 R6 numbers remain the reference until a full on/off pair is re-measured.

## Multi-agent handoff notes

- On WSL accessing this Windows worktree, pass `</dev/null` when invoking `git.exe`, `node.exe`, `python.exe`, `gh.exe`, or `powershell.exe` so WSL interop does not block on stdin.
- Playwright + Chromium for E2E tests: `D:\My_Project_WithAI\CJK\cjk-context-font-r1\.tmp-r1-venv\Scripts\python.exe` and `%LOCALAPPDATA%\ms-playwright\chromium-1243\chrome-win64\chrome.exe`.
- **Windows/PowerShell caveat**: never rewrite source files with `Set-Content`/`Out-File` in PowerShell 5.1 — it defaults to ANSI and adds a BOM, which corrupts Chinese text and breaks `build.py`. Use `[System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))`.
- Legacy worktrees (`r1`, `r2`, `r3`, `r4`, `r5`, `r5-review`, `repo`, `r64-baseline`) kept untouched; `r1` hosts the Playwright venv.
- No Chrome Web Store submission without separate user authorization.