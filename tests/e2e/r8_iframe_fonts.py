"""R8 iframe coverage: embedded frames must receive the same treatment.

Loads a local fixture whose parent page is Chinese while the embedded frame
mixes Japanese, Chinese and Korean comments, then verifies that the frame's own
document gets classes and fonts, and that the top document still answers page
queries normally.
"""
import argparse
import json
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from r1_harness import EXTENSION, FIXTURES, serve_directory, write_json

CHECK_CHILD = """() => {
  const read = id => {
    const el = document.getElementById(id);
    return el ? {
      language: el.dataset.cjkcfLanguage || null,
      applied: el.dataset.cjkcfApplied === "1",
      font: getComputedStyle(el).fontFamily.slice(0, 90)
    } : null;
  };
  return {
    applied: document.querySelectorAll('[data-cjkcf-applied="1"]').length,
    ja: read("embedJa"),
    zh: read("embedZh"),
    ko: read("embedKo")
  };
}"""

CHECK_TOP = """() => ({
  applied: document.querySelectorAll('[data-cjkcf-applied="1"]').length,
  enabled: document.documentElement.dataset.cjkcfEnabled || null,
  zh: document.getElementById("topZh")?.dataset.cjkcfLanguage || null,
  ja: document.getElementById("topJa")?.dataset.cjkcfLanguage || null
})"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chromium", required=True)
    args = parser.parse_args()
    result = {"status": "INCOMPLETE", "checks": {}}
    try:
        with serve_directory(FIXTURES) as base:
            url = f"{base}/r8_iframe_parent.html"
            with tempfile.TemporaryDirectory(prefix="cjkcf-r8-frame-") as profile, sync_playwright() as pw:
                ctx = pw.chromium.launch_persistent_context(
                    profile, executable_path=args.chromium, headless=False, chromium_sandbox=True,
                    args=[f"--disable-extensions-except={EXTENSION}", f"--load-extension={EXTENSION}"],
                )
                try:
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(url, wait_until="load", timeout=20000)
                    if not ctx.service_workers:
                        ctx.wait_for_event("serviceworker", timeout=10000)
                    page.wait_for_timeout(2500)
                    result["frames"] = len(page.frames)
                    child = page.frames[1] if len(page.frames) > 1 else None
                    result["child"] = child.evaluate(CHECK_CHILD) if child else None
                    result["top"] = page.evaluate(CHECK_TOP)
                    data = result["child"] or {}
                    result["checks"]["frameLoaded"] = child is not None
                    result["checks"]["childApplied"] = (data.get("applied") or 0) >= 3
                    result["checks"]["childJa"] = (data.get("ja") or {}).get("language") == "ja"
                    result["checks"]["childZh"] = (data.get("zh") or {}).get("language") == "zh-Hans"
                    result["checks"]["childKo"] = (data.get("ko") or {}).get("language") == "ko"
                    result["checks"]["childFontJa"] = "Noto Sans JP" in ((data.get("ja") or {}).get("font") or "")
                    result["checks"]["topApplied"] = (result["top"].get("applied") or 0) >= 2
                    result["checks"]["topEnabled"] = result["top"].get("enabled") == "true"
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(args.output.parent / "iframe.png"), full_page=False)
                    result["status"] = "PASS" if all(result["checks"].values()) else "FAIL"
                finally:
                    ctx.close()
    except Exception as error:
        result["error"] = repr(error)[:300]
    write_json(args.output, result)
    print(json.dumps({"status": result["status"], "checks": result["checks"],
                      "error": result.get("error")}, ensure_ascii=False), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())