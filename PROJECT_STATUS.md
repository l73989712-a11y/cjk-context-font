# Project status

Updated 2026-12-10. `main` is synchronized at v1.2.0 (`git log` is authoritative).

## Working baseline

- **v1.2.0** builds on v1.1.0 with:
  - Strictly GB2312/Big5-excluded Japanese Shinjitai detection (`JAPANESE_SHINJITAI_HINTS`, 76 characters) in `src/content/core.js`, accurately recognizing pure-Han Japanese headings/terms (`東京駅`, `図書館`, `経済新聞`, `発売予定`) in balanced mode while preserving conservative-mode restraint and zero SC/TC false positives.
  - Options page polish: inline language switching for dictionary entries, live count badges for dictionary/rules/site configs, and a dirty-state "有未保存更改" badge next to Save.
  - All v1.1.0 features: cross-platform font presets, Canvas 2D local font-availability probing, instant filters, live storage sync, sanitized rule imports, popup language summary & quick dictionary, and adapters for Bilibili, YouTube, ChatGPT, Gemini, Claude, DeepSeek, X/Twitter, GitHub, Pixiv, Niconico, and Wikipedia.
- Local ready-to-load unpacked extension directory: `D:\My_Project_WithAI\CJK\cjk-context-font-r6-performance\dist\chromium`.
- Formal archives in `dist/`: `cjk-context-font-1.2.0-chromium.zip` and `cjk-context-font-1.2.0-source.zip`.

## Completed verification (2026-12-10)

- **Static, unit, docs, release & package checks**: `check`, `docs:check`, 50/50 unit tests (`npm test`), `release:check`, `test:package`, and `benchmark` all PASS.
- **Real-browser E2E**: `v11_ui_features.py` (13/13 PASS), `r1_harness.py` local (PASS), `r4_chrome_ui_smoke.py` (real Google Chrome Stable Developer Mode Load unpacked + `Noto Sans JP` / `Microsoft YaHei UI` fonts, PASS), `manual_corrections.py` (11/11 PASS), `r5_popup_smoke.py` (Chromium + Edge, PASS).

## Legacy worktree audit (2026-12-10, non-destructive)

All 8 legacy worktrees' `HEAD` commits are already merged into `main`:
- Clean: `cjk-context-font-r1` (contains `.tmp-r1-venv` used for Playwright E2E — do not delete without relocating venv), `r2`, `r4`, `r5`, `r5-review`.
- Local uncommitted experiments preserved untouched: `cjk-context-font-repo` (older popup test draft already superseded in `main`), `cjk-context-font-r3` (`M tests/e2e/r3_niconico_probe.py`), `cjk-context-font-r64-baseline` (`?? tests/e2e/r6_render_profile.py`).

## Multi-agent handoff notes

- On WSL accessing this Windows worktree, pass `</dev/null` when invoking `git.exe`, `node.exe`, `python.exe`, `gh.exe`, or `powershell.exe` so WSL interop does not block on stdin.
- Playwright + Chromium for E2E tests: `D:\My_Project_WithAI\CJK\cjk-context-font-r1\.tmp-r1-venv\Scripts\python.exe` and `%LOCALAPPDATA%\ms-playwright\chromium-1243\chrome-win64\chrome.exe`.
- No Chrome Web Store submission without separate user authorization.
