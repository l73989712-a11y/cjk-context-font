# R4 compatibility and visual evidence

Run from the R4 worktree with the existing Playwright Python environment. Build first; set `CHROMIUM_PATH` to the known installed Playwright Chromium executable.

```powershell
python scripts/build.py
python tests/e2e/r4_browser_matrix.py --output evidence/r4/browser-matrix-new
python tests/e2e/r4_youtube_comment.py --output evidence/r4/youtube-comment-new
python tests/e2e/r4_responsive_matrix.py --output evidence/r4/responsive-new
python tests/e2e/r4_churn_smoke.py --output evidence/r4/churn-new
python tests/e2e/r4_chrome_ui_smoke.py --output evidence/r4/chrome-ui-new
```

Browser matrix: disposable profiles, requested Chromium sandbox, no personal profiles or browser policy changes. Tests require actual extension service worker and content application. Controlled fixture tests exact language, first CSS family, nonempty actual platform fonts within an explicit allow-list, preserved structure, protected Ruby/input, zero wrappers, no new horizontal overflow on sampled elements, working button, controlled missing-primary fallback, and disable/restore. 32 assertions per loaded browser. Screenshot capture is evidence, not automatically visual acceptance. Exit 0 all selected browsers PASS; 1 any failure; 2 incomplete/BLOCKED. Stock Chrome refusing the unpacked launch does not establish that the extension is incompatible when installed through supported UI.

YouTube probe: public search, at most two query attempts; kana-bearing visible text in first 24 comment body elements, at most 12 elements. No login or posting. Exact text hash/path/node index pairing, element-level CDP fonts, short text prefix only. OBSERVED means pairs collected, not a linguistic correctness rate; exit 2 if no pairs. Page activity and layout are not globally settled by a bounded wait. Screenshots may contain public text. Do not treat no accessible comments as extension failure.

Responsive matrix repeats the same assertions at 390×844 and 768×900 desktop-browser viewports; it is not a mobile-browser test. The churn smoke exercises 12 cycles per browser, replacing 40 surviving texts and removing/inserting 20 nodes per cycle, with fixed expected language, CDP samples, queue drain, Ruby protection and no reapplication after disable. It is bounded local evidence, not a memory or sustained live-site benchmark.

Chrome UI smoke is an optional Windows-only investigation in an isolated profile. It stops unless the native folder chooser and controls are uniquely attributable to that Chrome process; the first attempt was BLOCKED at this step. No global keyboard input, policy changes, or personal profile access. Do not treat installation failure as font-rendering failure or bypass the ownership checks.

Use fresh output directories. Evidence ignored by Git. Preserve R3 frozen tree and its pending probe independently. Visual review and browser/OS/font environments beyond the measured cases remain separate gates.
