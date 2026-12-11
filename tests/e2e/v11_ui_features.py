"""Real-browser E2E verification for v1.1.0 Options and Popup UX features."""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION, serve_directory, write_json


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chromium", required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    result = {"status": "FAIL", "checks": {}}
    checks = result["checks"]

    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-v11-ui-") as tmp:
            root = Path(tmp)
            fixtures = root / "fixtures"
            fixtures.mkdir()
            (fixtures / "index.html").write_text(
                """<!doctype html><meta charset="utf-8"><title>v1.1 UI Test</title>
                <p id="ja">残酷な天使のテーゼ</p>
                <p id="zh">这个视频展示字体效果</p>
                <p id="han">自然</p>""",
                encoding="utf-8",
            )
            import_file = root / "rules-import.json"
            import_file.write_text(
                json.dumps(
                    {
                        "format": "cjk-context-font-rules",
                        "version": 2,
                        "siteRules": [
                            {"host": "example.org", "selector": ".valid-rule", "language": "ja", "sample": "テスト"},
                            {"host": "example.org", "selector": ".bad-rule", "language": "invalid-lang"},
                        ],
                        "siteConfigs": {"HTTPS://Example.ORG/": {"enabled": True, "defaultLanguage": "zh-Hant"}},
                        "dictionaryEntries": [
                            {"term": "導入語", "language": "ja", "matchMode": "exact", "host": ""},
                            {"term": "bad", "language": "en", "matchMode": "exact", "host": ""},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            with sync_playwright() as pw, serve_directory(fixtures) as base:
                ctx = pw.chromium.launch_persistent_context(
                    str(root / "profile"),
                    executable_path=args.chromium,
                    headless=False,
                    chromium_sandbox=True,
                    args=[
                        f"--disable-extensions-except={EXTENSION}",
                        f"--load-extension={EXTENSION}",
                    ],
                )
                try:
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(base + "/index.html?cjkcf_test=1", wait_until="domcontentloaded")
                    page.locator('#ja[data-cjkcf-applied="1"]').wait_for(timeout=15000)

                    worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=10000)
                    origin = worker.url.rsplit("/", 1)[0]

                    # 1. Options page: font availability badges, presets, dictionary Enter + filter, live sync, sanitized import
                    opts = ctx.new_page()
                    opts.goto(origin + "/options.html", wait_until="domcontentloaded")
                    opts.locator('[data-font-status="jaSans"]').wait_for(state="visible", timeout=10000)
                    opts.wait_for_timeout(300)

                    ja_status = opts.locator('[data-font-status="jaSans"]').inner_text()
                    checks["installedFontBadgeDetected"] = ja_status.startswith("✓ 已命中：") or ja_status.startswith("⚠ 未检测到")

                    # Force a nonexistent font stack and verify warning badge
                    opts.locator("#jaSans").fill('"NonExistentCJKFont98765", sans-serif')
                    opts.wait_for_timeout(150)
                    checks["missingFontBadgeWarns"] = "未检测到" in opts.locator('[data-font-status="jaSans"]').inner_text()

                    # Click preset button and verify all font inputs update + dirty badge appears and clears on save
                    opts.locator('[data-font-preset="noto"]').click()
                    opts.wait_for_timeout(150)
                    checks["fontPresetApplied"] = "Noto Sans CJK JP" in opts.locator("#jaSans").input_value()
                    checks["dirtyBadgeShowsAndClears"] = opts.locator("#dirtyBadge").is_visible()
                    opts.locator("#save").click()
                    opts.wait_for_timeout(200)
                    checks["dirtyBadgeShowsAndClears"] = checks["dirtyBadgeShowsAndClears"] and not opts.locator("#dirtyBadge").is_visible()

                    # Test custom preview text updates all 8 preview cards and restores defaults on clear
                    opts.locator("#customPreviewText").fill("直骨角刃誤門")
                    opts.wait_for_timeout(120)
                    custom_ok = opts.locator('[data-preview-font="jaSans"]').inner_text() == "直骨角刃誤門"
                    opts.locator("#customPreviewText").fill("")
                    opts.wait_for_timeout(120)
                    checks["customPreviewTextWorks"] = custom_ok and "東京" in opts.locator('[data-preview-font="jaSans"]').inner_text()

                    # Add dictionary entries (one via click, one via Enter) and test filter
                    opts.locator("#dictionaryTerm").fill("紅蓮華")
                    opts.locator("#addDictionary").click()
                    opts.wait_for_timeout(200)
                    opts.locator("#dictionaryTerm").fill("星海社")
                    opts.locator("#dictionaryTerm").press("Enter")
                    opts.wait_for_timeout(200)
                    checks["dictionaryAddedViaClickAndEnter"] = (
                        opts.locator("#dictionaryList .rule-item").count() == 2
                        and opts.locator("#dictionaryCount").inner_text().strip() == "2"
                    )
                    # Inline edit language on first dictionary item
                    opts.locator("#dictionaryList .inline-select").first.select_option("zh-Hant")
                    opts.wait_for_timeout(250)
                    checks["dictionaryInlineEditWorks"] = "繁体中文" in opts.locator("#dictionaryList .rule-item").first.inner_text()

                    opts.locator("#dictionaryFilter").fill("星海")
                    opts.wait_for_timeout(150)
                    checks["dictionaryFilterWorks"] = (
                        opts.locator("#dictionaryList .rule-item").count() == 1
                        and "星海社" in opts.locator("#dictionaryList").inner_text()
                    )
                    opts.locator("#dictionaryFilter").fill("")

                    # Test bulk dictionary add
                    opts.locator("#bulkDictionaryPanel summary").click()
                    opts.locator("#bulkDictionaryText").fill("東京駅\n図書館\n東京駅")
                    opts.locator("#addBulkDictionary").click()
                    opts.wait_for_timeout(250)
                    checks["bulkDictionaryAddWorks"] = opts.locator("#dictionaryList .rule-item").count() == 4

                    # Test sanitized rule import via #importFile
                    opts.locator("#importFile").set_input_files(str(import_file))
                    opts.wait_for_timeout(400)
                    rules_text = opts.locator("#rulesList").inner_text()
                    status_text = opts.locator("#status").inner_text()
                    checks["sanitizedImportKeptValidOnly"] = (
                        ".valid-rule" in rules_text
                        and ".bad-rule" not in rules_text
                        and opts.locator("#rulesList .rule-item").count() == 1
                        and "1 条规则" in status_text
                        and "1 条词典" in status_text
                    )

                    # Test live storage sync into open Options tab + rules filter
                    worker.evaluate(
                        """async () => {
                          const { siteRules = [] } = await chrome.storage.local.get({ siteRules: [] });
                          siteRules.push({ id: 'live-sync-1', host: 'live.test', selector: '.synced', language: 'ko', sample: '한국어', createdAt: Date.now() });
                          await chrome.storage.local.set({ siteRules });
                        }"""
                    )
                    opts.wait_for_timeout(350)
                    checks["optionsLiveStorageSync"] = opts.locator("#rulesList .rule-item").count() == 2
                    opts.locator("#rulesFilter").fill("live.test")
                    opts.wait_for_timeout(150)
                    checks["rulesFilterWorks"] = opts.locator("#rulesList .rule-item").count() == 1

                    # Test adding and inline-editing site config in Options
                    opts.locator("#siteConfigHost").fill("https://example.jp/path")
                    opts.locator("#siteConfigLanguage").select_option("ja")
                    opts.locator("#addSiteConfig").click()
                    opts.wait_for_timeout(200)
                    added_ok = "example.jp" in opts.locator("#siteConfigsList").inner_text()
                    opts.locator("#siteConfigsList .rule-item").filter(has_text="example.jp").locator("select").first.select_option("false")
                    opts.wait_for_timeout(200)
                    checks["siteConfigAddAndEditWorks"] = added_ok and "已停用" in opts.locator("#siteConfigsList .rule-item").filter(has_text="example.jp").inner_text()

                    # Test Playground quick-add-to-dictionary updates result immediately
                    opts.locator("#playgroundText").fill("未知詞彙測試")
                    opts.locator("#playgroundFixLanguage").select_option("zh-Hant")
                    opts.locator("#playgroundAddToDictionary").click()
                    opts.wait_for_timeout(250)
                    checks["playgroundQuickAddWorks"] = '"user-dictionary-exact"' in opts.locator("#playgroundResult").inner_text()
                    opts.close()

                    # 2. Popup: language summary + quick dictionary add reflected on live page
                    # Point the Japanese stack at a font that cannot exist so the
                    # "applied but falling back" warning is deterministic.
                    worker.evaluate(
                        """async () => {
                          await chrome.storage.sync.set({ jaSans: '"NonExistentCJKFont98765", sans-serif' });
                        }"""
                    )
                    page.wait_for_timeout(500)
                    page.bring_to_front()
                    with ctx.expect_page(timeout=8000) as pending:
                        worker.evaluate(
                            "() => chrome.windows.create({ url: chrome.runtime.getURL('popup.html'), type: 'popup', width: 380, height: 640 })"
                        )
                    popup = pending.value
                    popup.wait_for_url(origin + "/popup.html", timeout=8000)
                    popup.locator("#languageSummary").wait_for(state="visible", timeout=8000)
                    summary_text = popup.locator("#languageSummary").inner_text()
                    checks["popupLanguageSummaryVisible"] = "日文" in summary_text and "简中" in summary_text

                    popup.locator("#fontWarning").wait_for(state="visible", timeout=8000)
                    checks["popupFlagsMissingFont"] = "未检测到" in popup.locator("#fontWarning").inner_text()

                    popup.locator("#quickDictPanel summary").click()
                    popup.locator("#quickDictTerm").fill("自然")
                    popup.locator("#quickDictLanguage").select_option("ja")
                    popup.locator("#quickDictScope").select_option("site")
                    popup.locator("#quickDictAdd").click()
                    popup.locator("#quickDictStatus").wait_for(state="visible", timeout=5000)
                    checks["popupQuickDictSaved"] = "已加入本站词典" in popup.locator("#quickDictStatus").inner_text()

                    page.wait_for_function(
                        "document.querySelector('#han')?.dataset.cjkcfLanguage === 'ja'",
                        timeout=10000,
                    )
                    checks["popupQuickDictAppliedToPage"] = True
                    popup.close()
                finally:
                    ctx.close()
    except Exception as exc:
        result["error"] = repr(exc)

    result["status"] = "PASS" if len(checks) == 18 and all(checks.values()) and not result.get("error") else "FAIL"
    write_json(args.output / "v11-ui.json", result)
    print(json.dumps(result, ensure_ascii=True), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
