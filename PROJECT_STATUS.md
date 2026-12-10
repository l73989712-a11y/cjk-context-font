# Project status

Updated 2026-12-10. `main` and `codex/usability-baseline` are synchronized at v1.0.0 (`git log` is authoritative).

## Working baseline

- History through R7.3 plus the current usability batch includes dynamic-page and large-document work, Bilibili search handling, opt-in open Shadow DOM discovery, streaming-safe AI chat adapters (ChatGPT, Gemini, Claude, DeepSeek), protected manual correction targets with clean wrapper unwrapping, and a live per-language summary in the extension popup.
- `npm run package` produces local installable Chromium and source ZIPs in `dist/`. The source ZIP uses working-tree content of Git-tracked/staged paths; review it before sharing.
- Other historical worktrees (`cjk-context-font-r1`..`r5`, `r64-baseline`) and local ignored `evidence/` may contain valuable work; inspect them before cleanup. A local baseline backup exists outside this worktree (`cjk-local-backup-20261210-baseline`).

## Completed verification (2026-12-10)

- **Static, unit, docs, release & package checks**: `check`, `docs:check`, 45/45 unit tests (`npm test`), `release:check`, `test:package`, and `benchmark` (60k classifications, 99.99% warm cache hit rate) all PASS.
- **Google Chrome Stable supported UI install + toolbar popup**: Verified in an isolated profile via `chrome://extensions` Developer Mode -> Load unpacked (`tests/e2e/r4_chrome_ui_smoke.py`, `evidence/chrome-owned-dialog/chrome-ui.json`), confirming actual rendered platform fonts (`Noto Sans JP`, `Microsoft YaHei UI`), and verified clicking the real Chrome Stable toolbar button opens the live extension popup (`evidence/toolbar-probe.py`).
- **Manual corrections E2E**: 11/11 checks PASS (`tests/e2e/manual_corrections.py`, `evidence/manual-candidate-v2/manual.json`), covering temporary apply/clear, selection wrap & clean DOM unwrap, persistent site rules across reload/remove, context-menu dictionary save/remove, and protected targets (`pre`, `ruby`, `contenteditable`, `data-cjkcf-ignore`) left untouched.
- **Sustained AI conversation soak**: 120s synthetic `chatgpt.com` streaming soak PASS (`tests/e2e/conversation_soak.py`, `evidence/conversation-soak-revised/conversation.json`), 0 queue drops, bounded heap (~2.3–3.2 MB), actual platform fonts verified.
- **Popup/Options & loaded-extension smoke**: Chromium & Edge popup/options smoke PASS (`evidence/popup-v2/popup-smoke.json`), `test_loaded_extension.py` PASS.

## Next work & release gates

1. **Real-world public site spot-checks & user feedback**: Exercise live Gemini/ChatGPT/Bilibili/YouTube/Niconico sessions during daily use and tune any remaining font fallback or ambiguous-Han edge cases.
2. **v1.0.0 GitHub Release & post-release iteration**: `main` is synced and tagged `v1.0.0` on GitHub. Continue iterating on real-site feedback in feature branches for `1.0.1` / `1.1.0`. No Chrome Web Store submission without separate user authorization.
3. **Worktree housekeeping**: Once `main` is synced and verified, archive or remove obsolete R1–R5 worktrees only after confirming no unique uncommitted work remains.

## Multi-agent handoff notes

- On WSL accessing this Windows worktree, pass `</dev/null` when invoking `git.exe`, `node.exe`, `python.exe`, or `powershell.exe` so WSL interop does not block on stdin.
- Playwright + Chromium for E2E tests are installed in `D:\My_Project_WithAI\CJK\cjk-context-font-r1\.tmp-r1-venv\Scripts\python.exe` and `%LOCALAPPDATA%\ms-playwright\chromium-1243\chrome-win64\chrome.exe`.
- Start with `npm run check`, `npm run docs:check`, `npm test`, `npm run release:check`, `npm run test:package`. See `docs/testing.md` for E2E commands.
