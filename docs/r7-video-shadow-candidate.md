# R7.3 video pages and complete open Shadow Root discovery

Date: 2026-12-10. Base: 613a00c.
Status: FUNCTIONAL CANDIDATE PASS; real comment-body acceptance remains open. 43 unit tests, 34 existing browser checks (14 shadow, 5 scan lifecycle, 6 dynamic, 9 highlight), 8 new discovery checks passed; syntax/build passed.

## Public-site observations

Existing public video fixtures in disposable unauthenticated Chromium profiles; no posting or daily browser changes. Both HTTP 200, screenshots captured.

| Site | Before marked/rendered | After scrolling marked/rendered | After settled |
| --- | ---: | ---: | --- |
| YouTube | 69/69 | 146/146 | yes |
| Bilibili | 101/107 | 151/159 | no (bounded wait) |

Both final diagnostic snapshots had queueLength 0 and no lastError. These light-DOM inventory counts are not comment-specific accuracy. YouTube observed 18 comment threads / 20 content elements; first 12 sampled components had no CJK rows. Bilibili observed 2 comment components, 20 open Shadow Roots and 6 rendered CJK text rows within shadow scope, zero directly marked by default. These include labels/buttons and are not confirmed comment bodies. Separate opt-in/off probe saw no target components across all phases; BLOCKED (zero matched samples), not a pass or evidence of extension failure.

## Reproduced defect and fix

Old shadow discovery used querySelectorAll snapshot and a hard 2500-element inspection limit per root. A controlled fixture with 3200 ordinary elements before a late host reproduced missed late and nested open Shadow Roots. Replace the hard cap and static element snapshot with a removal-aware NodeIterator over SHOW_ELEMENT, advancing at most SCAN_DISCOVERY_NODES per slice under the existing time deadline. Preserve opt-in, protected host checks, existing shadow styles and observer cleanup. No closed-root access, default changes, new permissions, or page-policy changes.

Synthetic baseline 6/8, candidate 8/8: default off, early host, late host, nested root, protected host, newly inserted dynamic host, opt-out cleanup, no wrappers/errors. Both missed checks were late/nested discovery. This is a reproducible defect independent of whether it caused the public Bilibili observation. No public post-fix claim.

## Evidence

- tests/e2e/r7_comment_shadow_probe.py: bounded public off/on/restored observation; hashes rather than raw comment text in output.
- tests/e2e/r7_shadow_large_discovery.py: isolated deterministic regression.
- evidence/r7/r73-video-pages/, r73-comment-shadow.json, r73-shadow-limit-baseline.json, r73-shadow-limit-candidate.json, r73-regression/ (local ignored raw evidence).

## Limits and next steps

Shadow opt-in now traverses all elements in slices; total work still scales with DOM size, no global resource bound. Late attachShadow on an already present host without observable light-DOM mutation is not solved by this change. Real comment-body coverage, same-site off/on/restored matched samples, visual public screenshot review, actual long ChatGPT/Gemini conversations, Chrome Stable installation, and R6.5 redundant writes remain open. No merge, push or daily browser installation.
