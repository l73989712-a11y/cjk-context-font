# Project status

Updated 2026-12-10. `main` is synchronized at v1.3.0 (`git log` is authoritative).

## Working baseline

- **v1.3.0** builds on v1.2.0 with:
  - Right-click **查看当前文字识别结果** (`cjkcf-inspect`) showing live classification language, confidence, reason, serif/sans style, or protected/skipped explanation right on the webpage via toast.
  - Keyboard shortcut (`Alt+Shift+C`, customizable in `chrome://extensions/shortcuts`, zero extra permissions) to toggle CJK Context Font on/off for the current site with immediate cleanup/rescan and toast feedback.
  - Expanded strict Simplified-only (+65 chars, verified absent from Big5 & Shift_JIS) and Traditional-only (`錄歷戶檔`) script hints in `src/content/core.js`.
  - All v1.0–v1.2 features: 76 Japanese Shinjitai hints, cross-platform font presets, Canvas 2D local font-availability probing, inline dictionary editing, counts & dirty badge, filters, live storage sync, sanitized rule imports, popup language summary & quick dictionary, and 11 site adapters (Bilibili, YouTube, ChatGPT, Gemini, Claude, DeepSeek, X/Twitter, GitHub, Pixiv, Niconico, Wikipedia).
- Local ready-to-load unpacked extension directory: `D:\My_Project_WithAI\CJK\cjk-context-font-r6-performance\dist\chromium`.
- Formal archives in `dist/`: `cjk-context-font-1.3.0-chromium.zip` and `cjk-context-font-1.3.0-source.zip`.

## Completed verification (2026-12-10)

- **Static, unit, docs, release & package checks**: `check`, `docs:check`, 51/51 unit tests (`npm test`), `release:check`, `test:package`, and `benchmark` all PASS.
- **Real-browser E2E**: `manual_corrections.py` (15/15 PASS including inspect toast & toggle-site hotkey), `v11_ui_features.py` (13/13 PASS), `r4_chrome_ui_smoke.py` (real Chrome Stable Developer Mode Load unpacked + `Noto Sans JP` / `Microsoft YaHei UI` fonts, PASS).

## Legacy worktree audit (2026-12-10, non-destructive)

All 8 legacy worktrees' `HEAD` commits are already merged into `main`:
- Clean: `cjk-context-font-r1` (contains `.tmp-r1-venv` used for Playwright E2E — do not delete without relocating venv), `r2`, `r4`, `r5`, `r5-review`.
- Local uncommitted experiments preserved untouched: `cjk-context-font-repo`, `cjk-context-font-r3` (`M tests/e2e/r3_niconico_probe.py`), `cjk-context-font-r64-baseline` (`?? tests/e2e/r6_render_profile.py`).

## Multi-agent handoff notes

- On WSL accessing this Windows worktree, pass `</dev/null` when invoking `git.exe`, `node.exe`, `python.exe`, `gh.exe`, or `powershell.exe` so WSL interop does not block on stdin.
- Playwright + Chromium for E2E tests: `D:\My_Project_WithAI\CJK\cjk-context-font-r1\.tmp-r1-venv\Scripts\python.exe` and `%LOCALAPPDATA%\ms-playwright\chromium-1243\chrome-win64\chrome.exe`.
- No Chrome Web Store submission without separate user authorization.
