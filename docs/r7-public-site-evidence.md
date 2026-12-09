# R7.1 browser and public-site evidence

Date: 2026-12-10. Extension implementation: d03cdb4 (R6.6).
Status: PARTIAL ACCEPTANCE — Edge/Chromium local fixtures passed; five public pages observed; Chrome Stable load blocked; real-site accuracy and visual acceptance remain open.

## Browser matrix

Existing R4 fixture, temporary independent profiles, existing installed binaries, no OS font or browser policy changes.

| Browser | Version | Result |
| --- | --- | --- |
| Google Chrome | 158.0.8127.108 | BLOCKED: unpacked extension did not apply to fixed page; zero functional checks |
| Edge | 154.0.4258.53 | 32/32 PASS |
| Playwright Chromium | 153.0.8010.12 | 32/32 PASS |

Matrix exit 2 reflects Chrome blocked, not a functional assertion failure. Both successful browsers confirmed CJK language/font selection and platform font samples, serif/sans, fallback, protected elements, structure, button behavior, overflow checks, and restoration. Eight screenshot files captured. Chromium off/on fixture screenshots were independently inspected in this session: visible text, ruby, input, link and button present; no obvious clipping in this fixture, modest layout difference. Not a general visual guarantee. Native Chrome installation and operation not verified.

## Public-site sampling

Playwright Chromium 1243; one isolated unauthenticated browser context per page, default safe DOM mode. All five pages HTTP 200, observed queue settled, zero diagnostic errors/drops, zero wrappers; all screenshots captured. Inventory is light DOM, first 1800 CJK candidate text nodes, rendered range (not strictly in viewport). Results are time-specific observations, not accuracy scores.

| Site | Rendered | Marked | Unmarked | Coverage | Truncated |
| --- | ---: | ---: | ---: | ---: | --- |
| YouTube search | 162 | 162 | 0 | 100% | no |
| Niconico search | 186 | 181 | 5 | 97.31% | no |
| Bilibili search | 245 | 216 | 29 | 88.16% | no |
| Wikipedia Chinese | 1617 | 1003 | 614 | 62.03% | yes |
| Wikipedia Japanese | 1601 | 946 | 655 | 59.09% | yes |

All 1303 unmarked rendered nodes were in multi-child containers (not all necessarily bugs); Bilibili 28 h3 text nodes and 1 p, Wikipedia mainly p. Niconico rescan matched 186/186 rendered nodes, no gained/lost marks. Actual-font samples exist for all five pages, but original sample selection is not language-stratified. Unmarked Wikipedia nodes can already render suitable site fonts. No ground-truth label accuracy calculated.

## Focused search probe

Bilibili second independent load: 218/247 marked; 29 unmarked. Unique unmarked parent structures sampled: fifteen h3 with em.keyword child, one p with span.user-video-desc-text. Language-stratified CDP actual-font samples: 4 Japanese -> Noto Sans JP; 4 simplified Chinese -> Microsoft YaHei UI; 1 traditional Chinese -> Microsoft JhengHei UI. These are sampled elements, not every glyph or a correctness proof. YouTube focused probe failed at wait_for_function because Trusted Types disallowed eval; not retried or disabled. Earlier public-site observation remains valid.

Code inspection: search.bilibili.com is not explicitly listed in the current Bilibili adapter names and falls back to generic; stable-container logic rejects CJK-bearing children other than transparent layout nodes. This suggests a bounded next experiment: explicitly add search host, preserve em.keyword highlight and existing language conflicts, verify a same-language title and mixed-language/explicit-lang negative cases before any new coverage claim. No production source changes in R7.1.

## Evidence / reproduction

Local ignored evidence: evidence/r7/browser-matrix/matrix.json and screenshots; evidence/r7/public-sites/{summary,audit,site-specific}.json and screenshots; evidence/r7/search-font-probe.json.
New reproducible tools: tests/e2e/r7_site_audit.py (aggregate only), tests/e2e/r7_search_font_probe.py (language-stratified CDP samples and structural metadata only).

Remaining: Chrome Stable normal install verification, public-site screenshot review (captures saved, not independently inspected), actual ChatGPT/Gemini long conversations and dynamic comment pages, gold-label accuracy, search-title adaptation, R6.5 idempotent writes (previous edit blocked), sustained memory/resource limits. No merge, push, daily browser profile changes, account sign-in or new permissions.
