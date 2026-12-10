# Project status

Updated 2026-12-10. `main` is synchronized at v1.1.0 (`git log` is authoritative).

## Working baseline

- **v1.1.0** builds on the v1.0.0 baseline with:
  - Cross-platform font presets (`Windows`, `Noto / Source Han`, `macOS`, `Serif`) and accurate local Canvas baseline font-availability badges in `options.html`.
  - Instant search/filter for personal dictionary & site rules, Enter-to-add, live `chrome.storage.onChanged` sync across tabs, and strictly sanitized rule imports (`Config.parseRulesImport` + 2 MB cap).
  - Popup quick-add personal dictionary panel (`#quickDictPanel`), live per-language summary refresh after toggles, and normal-window tab fallback without needing extra `tabs` permission.
  - Declarative site adapters for Bilibili, YouTube, ChatGPT, Gemini, Claude, DeepSeek, X/Twitter, GitHub, Pixiv, Niconico, and Wikipedia.
- `npm run package` produces deterministic `dist/cjk-context-font-1.1.0-chromium.zip` and `dist/cjk-context-font-1.1.0-source.zip`.

## Completed verification (2026-12-10)

- **Static, unit, docs, release & package checks**: `check`, `docs:check`, 49/49 unit tests (`npm test`), `release:check`, `test:package`, and `benchmark` all PASS.
- **v1.1.0 UI E2E** (`tests/e2e/v11_ui_features.py`, `evidence/v11-ui/v11-ui.json`): 11/11 PASS (installed-font badge, missing-font warning, preset apply, dictionary add/Enter/filter, sanitized import, live storage sync, rules filter, popup summary, quick dictionary add & live page application).
- **Manual corrections E2E** (`tests/e2e/manual_corrections.py`, `evidence/v11-manual/manual.json`): 11/11 PASS.
- **Chrome Stable + Edge + Chromium smoke**: `r4_chrome_ui_smoke.py` (real Chrome Stable Developer Mode Load unpacked + `Noto Sans JP` / `Microsoft YaHei UI` fonts), `r5_popup_smoke.py` (Chromium + Edge), `test_extension.py`, and `test_loaded_extension.py` all PASS.

## Next work

1. **Real-world daily usage & feedback**: Install `cjk-context-font-1.1.0-chromium.zip` from GitHub Releases in daily Chrome and gather real-site feedback for `1.1.1` / `1.2.0`.
2. **Optional worktree housekeeping**: Archive or remove obsolete R1–R5 worktrees once confirmed no unique uncommitted work remains.
3. **Browser store publishing**: Requires separate user authorization before submitting to Chrome Web Store.

## Multi-agent handoff notes

- On WSL accessing this Windows worktree, pass `</dev/null` when invoking `git.exe`, `node.exe`, `python.exe`, `gh.exe`, or `powershell.exe` so WSL interop does not block on stdin.
- Playwright + Chromium for E2E tests: `D:\My_Project_WithAI\CJK\cjk-context-font-r1\.tmp-r1-venv\Scripts\python.exe` and `%LOCALAPPDATA%\ms-playwright\chromium-1243\chrome-win64\chrome.exe`.
