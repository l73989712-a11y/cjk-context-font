"""R2 quality-gate harness.

R1 proved that the extension can be loaded and that evidence can be collected.
R2 adds substantive local assertions, dynamic DOM actions, switch-off/on visual
evidence, and a multi-dimensional state model for public smoke cases.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from r1_harness import (
    EXTENSION,
    FIXTURES,
    PUBLIC_CASES,
    capture_page,
    cdp_platform_fonts,
    css_and_dom_snapshot,
    local_diagnostics,
    serve_directory,
    write_json,
)


ROOT = Path(__file__).resolve().parents[2]

QUALITY_STATUSES = {"PASS", "FAIL", "BLOCKED", "SKIPPED", "UNKNOWN", "NOT_APPLICABLE"}
LOCAL_EXPECTED_LANGUAGES = {
    "#ja": "ja",
    "#zh": "zh-Hans",
    "#hant": "zh-Hant",
}
LOCAL_ALLOWED_FONTS = {
    "#ja": {"Noto Sans JP", "Noto Sans CJK JP", "Yu Gothic UI", "Yu Gothic", "Meiryo"},
    "#zh": {"Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC"},
    "#hant": {"Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC", "Source Han Sans TC"},
    "#dynamic p": {
        "Noto Sans JP", "Noto Sans CJK JP", "Yu Gothic UI", "Yu Gothic", "Meiryo",
    },
}

R2_PUBLIC_CASES = [
    ("youtube-search", "https://www.youtube.com/results?search_query=%E6%97%A5%E6%9C%AC%E8%AA%9E"),
    ("youtube-watch", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
    ("bilibili-search", "https://search.bilibili.com/all?keyword=%E6%97%A5%E6%9C%AC%E8%AA%9E"),
    ("bilibili-video", "https://www.bilibili.com/video/BV1GJ411x7h7"),
    ("niconico-search", "https://www.nicovideo.jp/search/%E6%97%A5%E6%9C%AC%E8%AA%9E"),
    ("wikipedia-zh", "https://zh.wikipedia.org/wiki/中文"),
    ("wikipedia-ja", "https://ja.wikipedia.org/wiki/日本語"),
]


def launch_context(playwright: Any, profile: Path, extension: bool) -> Any:
    args = [
        "--disable-dev-shm-usage",
        "--no-proxy-server",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if extension:
        args += [
            f"--disable-extensions-except={EXTENSION}",
            f"--load-extension={EXTENSION}",
        ]
    kwargs: dict[str, Any] = {
        "user_data_dir": str(profile),
        "headless": False,
        "chromium_sandbox": True,
        "viewport": {"width": 1280, "height": 720},
        "device_scale_factor": 1,
        "args": args,
    }
    executable = os.environ.get("CHROMIUM_PATH")
    if executable:
        kwargs["executable_path"] = executable
    return playwright.chromium.launch_persistent_context(**kwargs)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def screenshot_pair(page: Any, output: Path, prefix: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": "UNKNOWN",
        "screenshotCapture": "UNKNOWN",
        "comparability": "UNKNOWN",
        "visualReview": "UNKNOWN",
        "visualQuality": "UNKNOWN",
    }
    paths = {
        "full": output / f"{prefix}-full.png",
        "ja": output / f"{prefix}-ja.png",
        "zh": output / f"{prefix}-zh.png",
    }
    try:
        page.screenshot(path=str(paths["full"]), full_page=True, timeout=8_000)
        page.locator("#ja").screenshot(path=str(paths["ja"]), timeout=8_000)
        page.locator("#zh").screenshot(path=str(paths["zh"]), timeout=8_000)
    except Exception as exc:
        result["status"] = "BLOCKED"
        result["screenshotCapture"] = "BLOCKED"
        result["error"] = repr(exc)
        return result
    result["status"] = "PASS"
    result["screenshotCapture"] = "PASS"
    result["viewport"] = page.viewport_size
    result["deviceScaleFactor"] = 1
    result["files"] = {key: str(path) for key, path in paths.items()}
    result["sha256"] = {key: sha256(path) for key, path in paths.items()}
    return result


def local_expected(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """() => ({
          ja: document.querySelector('#ja')?.classList.contains('cjkcf-ja') === true,
          zh: document.querySelector('#zh')?.classList.contains('cjkcf-zh-hans') === true,
          hant: document.querySelector('#hant')?.classList.contains('cjkcf-zh-hant') === true,
          nicoWbr: document.querySelector('#nico-wbr')?.classList.contains('cjkcf-ja') === true,
          nicoKana: document.querySelector('#nico-kana')?.classList.contains('cjkcf-ja') === true,
          complexApplied: document.querySelector('#complex')?.dataset.cjkcfApplied === '1',
          complexLanguage: document.querySelector('#complex')?.dataset.cjkcfLanguage || null,
          complexReason: document.querySelector('#complex')?.dataset.cjkcfReason || null,
          complexChildren: [...(document.querySelector('#complex')?.childNodes || [])].map(node => ({
            text: node.textContent || '', tag: node.nodeType === Node.ELEMENT_NODE ? node.tagName : '#text',
            language: node.nodeType === Node.ELEMENT_NODE ? node.dataset.cjkcfLanguage || null : null,
            reason: node.nodeType === Node.ELEMENT_NODE ? node.dataset.cjkcfReason || null : null,
          })),
          rubyApplied: document.querySelectorAll('#ruby[data-cjkcf-applied="1"], #ruby [data-cjkcf-applied="1"]').length,
          rubyWrappers: document.querySelectorAll('#ruby [data-cjkcf-wrapper="1"]').length,
          wrappers: document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,
          dynamicApplied: document.querySelectorAll('#dynamic [data-cjkcf-applied="1"]').length,
          dynamicCount: document.querySelectorAll('#dynamic p').length,
          dynamicLanguage: document.querySelector('#dynamic p')?.dataset.cjkcfLanguage || null,
          dynamicFont: document.querySelector('#dynamic p') ? getComputedStyle(document.querySelector('#dynamic p')).fontFamily : null,
          jaFont: getComputedStyle(document.querySelector('#ja')).fontFamily,
          zhFont: getComputedStyle(document.querySelector('#zh')).fontFamily,
          hantFont: getComputedStyle(document.querySelector('#hant')).fontFamily,
        })"""
    )


def _cdp_font_assertions(cdp: list[dict[str, Any]]) -> dict[str, Any]:
    by_selector = {item.get("selector"): item for item in cdp if item.get("selector")}
    checks: dict[str, Any] = {}
    for selector, allowed in LOCAL_ALLOWED_FONTS.items():
        item = by_selector.get(selector)
        fonts = item.get("fonts", []) if item else []
        families = {font.get("familyName") for font in fonts if font.get("glyphCount", 0) > 0}
        glyphs = sum(int(font.get("glyphCount", 0) or 0) for font in fonts)
        checks[selector] = {
            "present": item is not None,
            "status": item.get("status") if item else "missing",
            "families": sorted(families),
            "glyphCount": glyphs,
"familyAllowed": bool(families and families <= allowed),
            "valid": bool(item and item.get("status") == "ok" and fonts and glyphs > 0 and families and families <= allowed),
        }
    return checks


def local_quality(page: Any, initial: dict[str, Any], final: dict[str, Any], initial_diag: dict[str, Any] | None, final_diag: dict[str, Any] | None, visual: dict[str, Any], cdp: list[dict[str, Any]]) -> dict[str, Any]:
    cdp_checks = _cdp_font_assertions(cdp)
    cdp_ok = all(check["valid"] for check in cdp_checks.values())
    l1_ok = all(initial.get(key) is True for key in ("ja", "zh", "hant", "nicoWbr", "nicoKana")) and initial.get("complexApplied") is not True
    css_expected = {
        "jaFont": LOCAL_ALLOWED_FONTS["#ja"],
        "zhFont": LOCAL_ALLOWED_FONTS["#zh"],
        "hantFont": LOCAL_ALLOWED_FONTS["#hant"],
    }
    # Controlled CJK-only fixture: first declared family must be one of the expected families.
    # An unrelated first family cannot be rescued by an allowed fallback later in the stack.
    def first_family_allowed(value, allowed):
        first = (value or "").split(",", 1)[0].strip().strip('"').strip("'").casefold()
        return first in {font.casefold() for font in allowed}
    css_checks = {
        key: first_family_allowed(initial.get(key), allowed)
        for key, allowed in css_expected.items()
    }
    css_checks["dynamicFont"] = first_family_allowed(final.get("dynamicFont"), LOCAL_ALLOWED_FONTS["#dynamic p"])
    l1_ok = l1_ok and final.get("dynamicLanguage") == "ja"
    l2_ok = all(css_checks.values())
    visual_capture = visual.get("screenshotCapture", "UNKNOWN")
    comparable = visual.get("comparability", "UNKNOWN")
    statuses = {
        "execution": "PASS",
        "extension": "PASS" if page.locator("html").get_attribute("data-cjkcf-enabled") == "true" else "FAIL",
        "content": "PASS" if initial.get("dynamicCount", 0) >= 4 else "FAIL",
        "L1": "PASS" if l1_ok else "FAIL",
        "L2": "PASS" if l2_ok else "FAIL",
        "L3": "PASS" if cdp_ok else "FAIL",
        "L4": "PASS" if visual_capture == "PASS" and comparable == "PASS" else ("BLOCKED" if visual_capture == "BLOCKED" else "UNKNOWN"),
        "stability": "PASS" if all(final.get(key) == 0 for key in ("wrappers","rubyWrappers","rubyApplied")) else "FAIL",
    }
    dynamic_ok = final.get("dynamicApplied") == final.get("dynamicCount") == 100
    mutation_ok = bool((final_diag or {}).get("counters", {}).get("mutationRecords", 0) > 0)
    queue_ok = all((final_diag or {}).get(key) == 0 for key in ("queueLength","pendingMutationRoots")) and (final_diag or {}).get("lastError") == ""
    statuses["content"] = "PASS" if dynamic_ok else "FAIL"
    statuses["stability"] = "PASS" if statuses["stability"] == "PASS" and mutation_ok and queue_ok else "FAIL"
    # A local machine gate can validate capture/comparability, not visual correctness.
    deterministic = "PASS" if all(value == "PASS" for value in statuses.values()) else "FAIL"
    capture_status = statuses["L4"]
    statuses["L4"] = visual.get("visualQuality", "UNKNOWN") if visual.get("visualReview") == "PASS" and capture_status == "PASS" else ("BLOCKED" if capture_status == "BLOCKED" else "UNKNOWN")
    overall = "FAIL" if deterministic == "FAIL" or statuses["L4"] == "FAIL" else ("PASS" if statuses["L4"] == "PASS" else "PARTIAL")
    return {
        "overall": overall,
        "deterministicOverall": deterministic,
        "visualEvidenceStatus": capture_status,
        "statuses": statuses,
        "assertions": {
            "initial": initial,
            "final": final,
            "dynamicAppliedThreshold": dynamic_ok,
            "mutationObserved": mutation_ok,
            "queueDrainedAndNoError": queue_ok,
            "initialDiagnostics": initial_diag,
            "finalDiagnostics": final_diag,
            "cdp": cdp,
            "cdpChecks": cdp_checks,
            "cssChecks": css_checks,
            "visualReview": visual.get("visualReview", "UNKNOWN"),
        },
    }


def run_local(output: Path) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    profile_off = Path(tempfile.mkdtemp(prefix="cjkcf-r2-off-"))
    profile_on = Path(tempfile.mkdtemp(prefix="cjkcf-r2-on-"))
    result: dict[str, Any] = {"label": "local-quality", "status": "FAIL"}
    try:
        with sync_playwright() as playwright, serve_directory(FIXTURES) as base:
            off = launch_context(playwright, profile_off, extension=False)
            try:
                off_page = off.pages[0] if off.pages else off.new_page()
                off_page.goto(f"{base}/dynamic.html?cjkcf_test=1", wait_until="domcontentloaded", timeout=15_000)
                baseline_visual = screenshot_pair(off_page, output, "local-off")
            finally:
                off.close()

            context = launch_context(playwright, profile_on, extension=True)
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(f"{base}/dynamic.html?cjkcf_test=1", wait_until="domcontentloaded", timeout=15_000)
                page.wait_for_function("document.querySelector('#ja')?.dataset.cjkcfApplied === '1'", timeout=15_000)
                initial = local_expected(page)
                initial_diag = local_diagnostics(page)
                on_visual = screenshot_pair(page, output, "local-on")

                page.evaluate("addDynamicItems(120)")
                page.wait_for_function(
                    "document.querySelectorAll('#dynamic [data-cjkcf-applied=\\\"1\\\"]').length >= 100",
                    timeout=20_000,
                    polling=50,
                )
                page.evaluate("document.querySelector('#dynamic p').textContent = '君の名は。更新'")
                page.wait_for_timeout(900)
                page.evaluate("document.querySelectorAll('#dynamic p').forEach((node, index) => { if (index >= 100) node.remove(); })")
                page.wait_for_timeout(700)
                final = local_expected(page)
                final_diag = local_diagnostics(page)
                cdp = [cdp_platform_fonts(page, selector) for selector in ("#ja", "#zh", "#hant", "#dynamic p")]
                visual = {
                    "status": "PASS" if baseline_visual.get("status") == "PASS" and on_visual.get("status") == "PASS" else "BLOCKED",
                    "screenshotCapture": "PASS" if baseline_visual.get("screenshotCapture") == "PASS" and on_visual.get("screenshotCapture") == "PASS" else "BLOCKED",
                    "baseline": baseline_visual,
                    "enabled": on_visual,
                    "comparability": "PASS" if baseline_visual.get("viewport") == on_visual.get("viewport") and baseline_visual.get("deviceScaleFactor") == on_visual.get("deviceScaleFactor") else "FAIL",
                    "visualReview": "UNKNOWN",
                    "visualQuality": "UNKNOWN",
                }
                visual["comparable"] = visual["comparability"] == "PASS"
                quality = local_quality(page, initial, final, initial_diag, final_diag, visual, cdp)
                result.update({
                    "status": "FAIL" if quality["overall"] == "FAIL" else quality["deterministicOverall"],
                    "statusScope": "deterministic-local-gate; visual quality separately recorded",
                    "quality": quality,
                    "browser": {
                        "serviceWorkersAfterLoad": [worker.url for worker in context.service_workers],
                        "extensionLoaded": any(worker.url.startswith("chrome-extension://") for worker in context.service_workers),
                        "profileIsolated": True,
                    },
                    "visual": visual,
                })
            finally:
                context.close()
    except Exception as exc:
        result["error"] = repr(exc)
    finally:
        shutil.rmtree(profile_off, ignore_errors=True)
        shutil.rmtree(profile_on, ignore_errors=True)
    write_json(output / "local-quality.json", result)
    return result


def public_quality(raw: dict[str, Any]) -> dict[str, Any]:
    dom = raw.get("dom") or {}
    fonts = [font for item in raw.get("cdpFonts", []) for font in item.get("fonts", [])]
    evidence = raw.get("qualityEvidence") or {}
    visual = raw.get("visual") or {
        "screenshotCapture": raw.get("screenshotCapture", "UNKNOWN"),
        "comparability": raw.get("comparability", "UNKNOWN"),
        "visualReview": raw.get("visualReview", "UNKNOWN"),
    }
    business = raw.get("businessContent") or {}
    statuses = {
        "execution": "PASS" if raw.get("status") == "PASS" else raw.get("status", "UNKNOWN"),
        "extension": "PASS" if dom.get("enabled") == "true" and dom.get("appliedCount", 0) > 0 else "UNKNOWN",
        "content": "PASS" if business.get("status", raw.get("contentEvidence")) == "PASS" else "UNKNOWN",
        "L1": evidence.get("L1", "UNKNOWN"),
        "L2": evidence.get("L2", "UNKNOWN"),
        "L3": evidence.get("L3", "UNKNOWN"),
        "L4": visual.get("visualQuality", "UNKNOWN") if visual.get("screenshotCapture") == "PASS" and visual.get("comparability") == "PASS" and visual.get("visualReview") == "PASS" else ("BLOCKED" if raw.get("visualEvidence") == "BLOCKED" else "UNKNOWN"),
        "stability": ("UNKNOWN" if "wrapperCount" not in dom else ("PASS" if dom["wrapperCount"] == 0 else "FAIL")),
    }
    hard_fail = any(value == "FAIL" for value in statuses.values())
    blocked = any(value in {"BLOCKED", "SKIPPED"} for value in statuses.values())
    incomplete = any(value not in {"PASS", "NOT_APPLICABLE"} for value in statuses.values())
    if hard_fail:
        overall = "FAIL"
    elif blocked or incomplete or statuses["execution"] != "PASS":
        overall = "PARTIAL"
    else:
        overall = "PASS"
    return {"overall": overall, "statuses": statuses, "evidence": {"fontSamples": len(fonts), "visualReview": visual.get("visualReview", "UNKNOWN")}}


def exit_code(*results: dict[str, Any]) -> int:
    """Return a stable CLI code after evidence has already been written.

    0 means all requested deterministic gates passed, 1 means a product or
    assertion failure, and 2 means the run completed but evidence is blocked or
    incomplete (common for unauthenticated public pages).
    """
    if not results:
        return 2
    statuses = [result.get("status") or result.get("overall") for result in results]
    if any(status == "FAIL" for status in statuses):
        return 1
    if any(status != "PASS" for status in statuses):
        return 2
    return 0


def deep_site_probe(page: Any, label: str) -> dict[str, Any]:
    selectors = {
        "youtube-watch": ["#title", "#comments", "ytd-comment-thread-renderer", "#content-text", "ytd-video-primary-info-renderer"],
        "bilibili-video": ["h1", ".video-title", ".reply-list", ".reply-item", ".bili-comment", ".video-desc"],
    }.get(label, [])
    for ratio in (0.25, 0.6, 0.95):
        page.evaluate("ratio => window.scrollTo(0, Math.floor(document.body.scrollHeight * ratio))", ratio)
        page.wait_for_timeout(900)
    counts = {selector: page.locator(selector).count() for selector in selectors}
    text = page.evaluate("() => (document.body?.innerText || '').length")
    return {
        "urlAfterScroll": page.url,
        "selectors": counts,
        "textLengthAfterScroll": text,
        "scrollHeight": page.evaluate("() => document.body?.scrollHeight || 0"),
    }


def run_public(output: Path, only: set[str] | None = None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="cjkcf-r2-public-"))
    results: list[dict[str, Any]] = []
    try:
        with sync_playwright() as playwright:
            context = launch_context(playwright, profile, extension=True)
            try:
                page = context.pages[0] if context.pages else context.new_page()
                for label, url in R2_PUBLIC_CASES:
                    if only and label not in only:
                        continue
                    raw = capture_page(page, output, label, url, True)
                    if label in {"youtube-watch", "bilibili-video"} and raw.get("status") == "PASS":
                        raw["deepProbe"] = deep_site_probe(page, label)
                    raw["quality"] = public_quality(raw)
                    results.append(raw)
            finally:
                context.close()
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    summary = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "results": results,
        "counts": {
            "total": len(results),
            "executionPass": sum(item["quality"]["statuses"]["execution"] == "PASS" for item in results),
            "qualityPass": sum(item["quality"]["overall"] == "PASS" for item in results),
            "partial": sum(item["quality"]["overall"] == "PARTIAL" for item in results),
            "fail": sum(item["quality"]["overall"] == "FAIL" for item in results),
        },
    }
    write_json(output / "public-quality.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence" / "r2" / "local")
    args = parser.parse_args()
    results: list[dict[str, Any]] = []
    if args.local:
        results.append(run_local(args.output))
    if args.public:
        public = run_public(args.output, set(args.only or []))
        results.append({"status": "FAIL" if public["counts"]["fail"] else ("PARTIAL" if public["counts"]["partial"] or not public["counts"]["total"] else "PASS")})
    if not args.local and not args.public:
        raise SystemExit("choose --local and/or --public")
    raise SystemExit(exit_code(*results))


if __name__ == "__main__":
    main()
