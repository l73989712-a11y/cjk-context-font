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
        "--no-sandbox",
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
    result: dict[str, Any] = {"status": "UNKNOWN", "comparable": True}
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
        result["error"] = repr(exc)
        return result
    result["status"] = "PASS"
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
          rubyApplied: document.querySelectorAll('#ruby [data-cjkcf-applied="1"]').length,
          rubyWrappers: document.querySelectorAll('#ruby [data-cjkcf-wrapper="1"]').length,
          wrappers: document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,
          dynamicApplied: document.querySelectorAll('#dynamic [data-cjkcf-applied="1"]').length,
          dynamicCount: document.querySelectorAll('#dynamic p').length,
          jaFont: getComputedStyle(document.querySelector('#ja')).fontFamily,
          zhFont: getComputedStyle(document.querySelector('#zh')).fontFamily,
        })"""
    )


def local_quality(page: Any, initial: dict[str, Any], final: dict[str, Any], initial_diag: dict[str, Any] | None, final_diag: dict[str, Any] | None, visual: dict[str, Any], cdp: list[dict[str, Any]]) -> dict[str, Any]:
    fonts_ok = all(any(font.get("glyphCount", 0) > 0 for font in item.get("fonts", [])) for item in cdp if item.get("selector") in {"#ja", "#zh"})
    statuses = {
        "execution": "PASS",
        "extension": "PASS" if page.locator("html").get_attribute("data-cjkcf-enabled") == "true" else "FAIL",
        "content": "PASS" if initial.get("dynamicCount", 0) >= 4 else "FAIL",
        "L1": "PASS" if initial.get("ja") and initial.get("zh") and initial.get("hant") else "FAIL",
        "L2": "PASS" if initial.get("jaFont") and initial.get("zhFont") else "FAIL",
        "L3": "PASS" if fonts_ok else "FAIL",
        "L4": visual.get("status", "UNKNOWN"),
        "stability": "PASS" if final.get("wrappers", 0) == 0 and final.get("rubyWrappers", 0) == 0 else "FAIL",
    }
    dynamic_ok = final.get("dynamicApplied", 0) >= max(100, final.get("dynamicCount", 0) - 20)
    mutation_ok = bool((final_diag or {}).get("counters", {}).get("mutationRecords", 0) > 0)
    statuses["content"] = "PASS" if dynamic_ok else "FAIL"
    statuses["stability"] = "PASS" if statuses["stability"] == "PASS" and mutation_ok else "FAIL"
    overall = "PASS" if all(value == "PASS" for value in statuses.values()) else "FAIL"
    return {
        "overall": overall,
        "statuses": statuses,
        "assertions": {
            "initial": initial,
            "final": final,
            "dynamicAppliedThreshold": dynamic_ok,
            "mutationObserved": mutation_ok,
            "initialDiagnostics": initial_diag,
            "finalDiagnostics": final_diag,
            "cdp": cdp,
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
                    "baseline": baseline_visual,
                    "enabled": on_visual,
                    "comparable": baseline_visual.get("viewport") == on_visual.get("viewport") and baseline_visual.get("deviceScaleFactor") == on_visual.get("deviceScaleFactor"),
                }
                quality = local_quality(page, initial, final, initial_diag, final_diag, visual, cdp)
                result.update({
                    "status": quality["overall"],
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
    statuses = {
        "execution": "PASS" if raw.get("status") == "PASS" else raw.get("status", "UNKNOWN"),
        "extension": "PASS" if dom.get("enabled") == "true" and dom.get("appliedCount", 0) > 0 else "UNKNOWN",
        "content": "PASS" if raw.get("contentEvidence") == "PASS" else "UNKNOWN",
        "L1": "UNKNOWN",
        "L2": "PASS" if any(item.get("fontFamily") for item in dom.get("sample", [])) else "UNKNOWN",
        "L3": "PASS" if any(font.get("glyphCount", 0) > 0 for font in fonts) else "UNKNOWN",
        "L4": raw.get("visualEvidence", "UNKNOWN"),
        "stability": "PASS" if dom.get("wrapperCount", 0) == 0 else "FAIL",
    }
    hard_fail = any(value == "FAIL" for value in statuses.values())
    blocked = any(value in {"BLOCKED", "SKIPPED"} for value in statuses.values())
    incomplete = any(value == "UNKNOWN" for value in statuses.values())
    if hard_fail:
        overall = "FAIL"
    elif blocked or incomplete or statuses["execution"] != "PASS":
        overall = "PARTIAL"
    else:
        overall = "PASS"
    return {"overall": overall, "statuses": statuses}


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
    run_local(args.output) if args.local else None
    if args.public:
        run_public(args.output, set(args.only or []))
    if not args.local and not args.public:
        raise SystemExit("choose --local and/or --public")


if __name__ == "__main__":
    main()
