# R7.2 Bilibili search highlight candidate

Date: 2026-12-10. Base: 24021cf (implementation d03cdb4).
Status: CANDIDATE PASS — 43 unit tests, 38 existing browser checks (4 mutation, 14 shadow, 7 adversarial, 6 dynamic, 7 settings), and 9 new highlight checks passed. Syntax and build passed.

## Implementation

- Explicitly include search.bilibili.com in the Bilibili adapter.
- Narrow transparent highlight exception: exact search host, h3.bili-video-card__info--tit, direct em.keyword child. Reject nested elements, explicit lang/dir/contenteditable/style, manual highlight language and existing protected/ignored nodes. Existing language conflict checks remain in place.
- Revalidate title when its highlight text is processed or highlight children are replaced. Clear stale automatic title classification on conflict; preserve existing manual title override.
- No DOM replacement in safe mode; no permissions, font stack or global classification policy changes.

## Tests

Synthetic response supplied inside a disposable browser, all fixture requests locally fulfilled; no real website content in this test. 9 checks: adapter, same-language Chinese and Japanese title, mixed/explicit-lang rejection, rich/protected rejection, highlight tag/color, dynamic conflict revocation, restored language consistency, no wrappers. Baseline 5/9, candidate 9/9.

Actual public search page (separate unauthenticated Chromium loads):
| Sample | Rendered | Marked | Unmarked | Coverage |
| --- | ---: | ---: | ---: | ---: |
| R7.1 first load | 245 | 216 | 29 | 88.16% |
| R7.1 focused second load | 247 | 218 | 29 | 88.26% |
| R7.2 candidate | 247 | 246 | 1 | 99.60% |

Candidate remaining unmarked node is a p, not an h3; zero unmarked h3 text nodes. Initial baseline had 28 unmarked h3 text nodes. Candidate HTTP 200, settled, zero diagnostic errors/drops/wrappers; screenshot saved. The independent public loads are not a paired identical snapshot. Coverage is not ground-truth language accuracy. Actual-font CDP samples were captured, not exhaustive and not specifically stratified by new title markers. Public screenshot not independently inspected in this phase.

## Evidence / reproducibility

tests/e2e/r7_bilibili_highlight.py, tests/unit/site-adapters.test.cjs.
Local ignored evidence/r7/r72-highlight-baseline.json, r72-highlight-candidate.json, r72-public-candidate/{bilibili-search.json,bilibili-search.png,audit.json}, r72-regression/.

## Limits

The targeted exception deliberately leaves generic rich text and video description spans unchanged. Attribute-only changes are not covered by the existing childList/characterData observer; explicit language/style mutation and optional applyLangAttribute mode were not separately tested. Current condition rejects any highlight lang attribute, including an extension-added one, so coverage may be reduced under that non-default mode. Manual/site-rule combinations need further checks. No claims about general page accuracy, actual per-glyph correctness, Chrome Stable installation, comment pages or long-running performance. No merge/push/daily browser changes.
