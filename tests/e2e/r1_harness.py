"""R1 browser evidence harness for the unpacked Chromium extension.

The harness keeps deterministic localhost checks separate from public-site
smoke tests. It writes machine-readable JSON, screenshots, console logs, and
CDP platform-font observations under the requested evidence directory.
"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"
EXTENSION = ROOT / "dist" / "chromium"

PUBLIC_CASES = [
    ("youtube-home", "https://www.youtube.com/"),
    ("bilibili-home", "https://www.bilibili.com/"),
    ("wikipedia-zh", "https://zh.wikipedia.org/wiki/中文"),
    ("wikipedia-ja", "https://ja.wikipedia.org/wiki/日本語"),
    ("niconico-home", "https://www.nicovideo.jp/"),
]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args: object) -> None:
        pass


UNSAFE_PORTS = {1719, 1720, 1723, 2049, 3659, 4045, 5060, 5061, 6000, 6566, 6665, 6666, 6667, 6668, 6669, 6697, 10080}


@contextlib.contextmanager
def serve_directory(path: Path):
    handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(path), **kwargs)
    server = None
    for _ in range(12):
        candidate = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = candidate.server_address[1]
        if port >= 1024 and port not in UNSAFE_PORTS:
            server = candidate
            break
        candidate.server_close()
    if server is None:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        thread.join(timeout=3)


def json_default(value: Any) -> str:
    return str(value)


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=json_default) + "\n",
        encoding="utf-8",
    )


def local_diagnostics(page: Page, timeout_ms: int = 3_000) -> dict[str, Any] | None:
    try:
        raw = page.locator("html").get_attribute("data-cjkcf-r1-diagnostics", timeout=timeout_ms)
        if raw:
            return json.loads(raw)
    except Exception:
        pass
    request_id = f"r1-{time.time_ns()}"
    page.evaluate(
        """requestId => window.postMessage(
          {source: "cjkcf-r1", type: "GET_DIAGNOSTICS", requestId}, "*")""",
        request_id,
    )
    try:
        return page.evaluate(
            """requestId => new Promise(resolve => {
              const handler = event => {
                if (event.source !== window || event.data?.source !== "cjkcf-r1" ||
                    event.data.type !== "DIAGNOSTICS" || event.data.requestId !== requestId) return;
                window.removeEventListener("message", handler);
                resolve(event.data.diagnostics ?? null);
              };
              window.addEventListener("message", handler);
              setTimeout(() => {
                window.removeEventListener("message", handler);
                resolve(null);
              }, 2500);
              window.postMessage({source: "cjkcf-r1", type: "GET_DIAGNOSTICS", requestId}, "*");
            })""",
            request_id,
        )
    except PlaywrightError:
        return None


def css_and_dom_snapshot(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const applied = [...document.querySelectorAll('[data-cjkcf-applied="1"]')];
          const wrappers = [...document.querySelectorAll('[data-cjkcf-wrapper="1"]')];
          const cjkPattern = /[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]/u;
          const excludedTags = new Set([
            "SCRIPT", "STYLE", "NOSCRIPT", "TEXTAREA", "INPUT", "SELECT", "OPTION",
            "CODE", "PRE", "KBD", "SAMP", "SVG", "MATH", "CANVAS", "IFRAME",
            "OBJECT", "EMBED", "RUBY", "RT", "RP", "TEMPLATE"
          ]);
          const candidateNodes = [];
          const walker = document.createTreeWalker(document.body || document, NodeFilter.SHOW_TEXT);
          while (walker.nextNode()) {
            const node = walker.currentNode;
            const parent = node.parentElement;
            const text = node.nodeValue || "";
            if (!parent || !cjkPattern.test(text)) continue;
            const style = getComputedStyle(parent);
            const excluded = excludedTags.has(parent.tagName) || Boolean(parent.closest(
              "[hidden],[aria-hidden='true'],[contenteditable='true'],ruby,rt,rp,script,style,pre,code"
            ));
            const visible = !excluded && style.display !== "none" && style.visibility !== "hidden" &&
              parent.getClientRects().length > 0;
            candidateNodes.push({
              text: text.slice(0, 160),
              chars: [...text].filter(char => cjkPattern.test(char)).length,
              visible,
              excluded,
              covered: Boolean(parent.closest('[data-cjkcf-applied="1"]')),
              tag: parent.tagName,
              id: parent.id || null
            });
          }
          const visibleCandidates = candidateNodes.filter(item => item.visible);
          const coveredCandidates = visibleCandidates.filter(item => item.covered);
          const excludedCandidates = candidateNodes.filter(item => item.excluded);
          const classes = {};
          for (const element of applied) {
            for (const name of element.classList) {
              if (name.startsWith("cjkcf-")) classes[name] = (classes[name] || 0) + 1;
            }
          }
          const sample = applied.slice(0, 20).map(element => {
            const style = getComputedStyle(element);
            return {
              tag: element.tagName,
              id: element.id,
              text: (element.textContent || "").slice(0, 120),
              classes: [...element.classList].filter(name => name.startsWith("cjkcf-")),
              language: element.dataset.cjkcfLanguage || null,
              reason: element.dataset.cjkcfReason || null,
              confidence: element.dataset.cjkcfConfidence || null,
              fontFamily: style.fontFamily,
              fontSize: style.fontSize,
              fontWeight: style.fontWeight,
              lineHeight: style.lineHeight,
              fontsCheck: document.fonts ? document.fonts.check(`16px ${style.fontFamily}`) : null,
            };
          });
          return {
            enabled: document.documentElement.dataset.cjkcfEnabled || null,
            appliedCount: applied.length,
            wrapperCount: wrappers.length,
            classes,
            coverage: {
              candidateTextNodes: candidateNodes.length,
              visibleCandidateTextNodes: visibleCandidates.length,
              coveredCandidateTextNodes: coveredCandidates.length,
              excludedCandidateTextNodes: excludedCandidates.length,
              candidateCharacters: visibleCandidates.reduce((sum, item) => sum + item.chars, 0),
              coveredCharacters: coveredCandidates.reduce((sum, item) => sum + item.chars, 0),
              samples: candidateNodes.slice(0, 30)
            },
            sample,
            title: document.title,
            textLength: (document.body?.innerText || "").length,
            shadowHosts: [...document.querySelectorAll("*")].filter(element => element.shadowRoot).length,
            iframeCount: document.querySelectorAll("iframe").length,
          };
        }"""
    )


def cdp_platform_fonts(page: Page, selector: str) -> dict[str, Any]:
    client = page.context.new_cdp_session(page)
    try:
        client.send("DOM.enable")
        client.send("CSS.enable")
        document = client.send("DOM.getDocument", {"depth": -1})
        node_id = client.send(
            "DOM.querySelector",
            {"nodeId": document["root"]["nodeId"], "selector": selector},
        )["nodeId"]
        if not node_id:
            return {"selector": selector, "status": "missing", "fonts": []}
        result = client.send("CSS.getPlatformFontsForNode", {"nodeId": node_id})
        return {"selector": selector, "status": "ok", **result}
    except Exception as exc:  # CDP support varies by Chromium channel.
        return {"selector": selector, "status": "error", "error": repr(exc), "fonts": []}
    finally:
        try:
            client.detach()
        except Exception:
            pass


def cdp_dynamic_sample_selectors(page: Page, limit: int = 12) -> list[dict[str, Any]]:
    return page.evaluate(
        """limit => [...document.querySelectorAll('[data-cjkcf-applied="1"]')]
          .slice(0, limit)
          .map((element, index) => {
            const selector = `[data-cjkcf-r2-sample="${index}"]`;
            element.setAttribute('data-cjkcf-r2-sample', String(index));
            return {selector, text: (element.textContent || '').slice(0, 160), tag: element.tagName};
          })""",
        limit,
    )


def clear_cdp_dynamic_samples(page: Page) -> None:
    page.evaluate("""() => document.querySelectorAll('[data-cjkcf-r2-sample]').forEach(element => element.removeAttribute('data-cjkcf-r2-sample'))""")


def business_content_probe(page: Any, label: str) -> dict[str, Any]:
    """Collect business-content evidence independently of extension markers."""
    selector_groups = {
        "youtube-search": ["ytd-video-renderer", "#video-title"],
        "youtube-watch": ["#title", "#description", "#comments"],
        "bilibili-search": [".bili-video-card", ".bili-video-card__info--tit"],
        "bilibili-video": ["h1", ".video-title", ".video-desc", ".reply-list"],
        "niconico-search": ["h1", "[data-testid]", "main"],
        "wikipedia-zh": ["h1", "#mw-content-text"],
        "wikipedia-ja": ["h1", "#mw-content-text"],
    }
    selectors = selector_groups.get(label, ["body"])
    counts = {selector: page.locator(selector).count() for selector in selectors}
    body_text_length = page.evaluate("() => (document.body?.innerText || '').length")
    target_region_present = any(value > 0 for value in counts.values())
    text_rendered = body_text_length >= 20
    return {
        "pageLoaded": True,
        "targetRegionPresent": target_region_present,
        "textRendered": text_rendered,
        "status": "PASS" if target_region_present and text_rendered else "UNKNOWN",
        "selectors": counts,
        "bodyTextLength": body_text_length,
    }


def capture_page(page: Page, output: Path, label: str, url: str, public: bool) -> dict[str, Any]:
    events: list[str] = []
    page.on("console", lambda message: events.append(f"console:{message.type}:{message.text}"))
    page.on("pageerror", lambda error: events.append(f"pageerror:{error}"))
    page.on("requestfailed", lambda request: events.append(f"requestfailed:{request.url}:{request.failure}"))
    result: dict[str, Any] = {
        "label": label, "url": url, "public": public, "status": "UNKNOWN",
        "screenshotCapture": "UNKNOWN", "comparability": "UNKNOWN",
        "visualReview": "UNKNOWN", "visualQuality": "UNKNOWN",
    }
    try:
        response = page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        result["httpStatus"] = response.status if response else None
        page.wait_for_timeout(1_500)
        page.evaluate("window.scrollTo(0, Math.min(document.body.scrollHeight, innerHeight * 1.5))")
        page.wait_for_timeout(1_000)
        result["dom"] = css_and_dom_snapshot(page)
        if public:
            result["businessContent"] = business_content_probe(page, label)
            result["contentEvidence"] = result["businessContent"]["status"]
        else:
            result["contentEvidence"] = "PASS"
        result["diagnostics"] = local_diagnostics(page)
        fixed_selectors = ["#ja", "#zh", "#hant", "#video-title", "#title", "h1", "body"]
        dynamic_samples = cdp_dynamic_sample_selectors(page)
        result["cdpFonts"] = [
            {**cdp_platform_fonts(page, sample["selector"]), **sample}
            for sample in dynamic_samples
        ]
        result["cdpFonts"] += [cdp_platform_fonts(page, selector) for selector in fixed_selectors]
        clear_cdp_dynamic_samples(page)
        result["status"] = "PASS"
        try:
            page.screenshot(path=str(output / f"{label}.png"), full_page=True, timeout=8_000)
            result["visualEvidence"] = "PASS"
            result["screenshotCapture"] = "PASS"
        except Exception as screenshot_error:
            result["visualEvidence"] = "BLOCKED"
            result["screenshotCapture"] = "BLOCKED"
            result["screenshotError"] = repr(screenshot_error)
    except Exception as exc:
        result["status"] = "BLOCKED" if public else "FAIL"
        result["error"] = repr(exc)
        try:
            result["dom"] = css_and_dom_snapshot(page)
            page.screenshot(path=str(output / f"{label}-failure.png"), full_page=True)
        except Exception as secondary:
            result["captureError"] = repr(secondary)
    result["events"] = events[:200]
    return result


def run(local: bool, public: bool, output: Path, only: set[str] | None = None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="cjkcf-r1-harness-"))
    results: list[dict[str, Any]] = []
    try:
        with sync_playwright() as playwright:
            executable = os.environ.get("CHROMIUM_PATH")
            kwargs: dict[str, Any] = {
                "user_data_dir": str(profile),
                "headless": False,
                "args": [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--no-proxy-server",
                    "--no-first-run",
                    "--no-default-browser-check",
                    f"--disable-extensions-except={EXTENSION}",
                    f"--load-extension={EXTENSION}",
                ],
            }
            if executable:
                kwargs["executable_path"] = executable
            context = playwright.chromium.launch_persistent_context(**kwargs)
            try:
                workers = [worker.url for worker in context.service_workers]
                write_json(output / "browser.json", {
                    "executable": executable,
                    "serviceWorkersAtStart": workers,
                    "extensionLoaded": any(worker.startswith("chrome-extension://") for worker in workers),
                    "profileIsolated": True,
                })
                page = context.pages[0] if context.pages else context.new_page()
                if local:
                    with serve_directory(FIXTURES) as base:
                        if not only or "local-dynamic" in only:
                            results.append(capture_page(page, output, "local-dynamic", f"{base}/dynamic.html?cjkcf_test=1", False))
                if public:
                    for label, url in PUBLIC_CASES:
                        if not only or label in only:
                            results.append(capture_page(page, output, label, url, True))
            finally:
                context.close()
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    summary = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "extension": str(EXTENSION),
        "results": results,
        "counts": {
            "total": len(results),
            "pass": sum(result["status"] == "PASS" for result in results),
            "fail": sum(result["status"] == "FAIL" for result in results),
            "blocked": sum(result["status"] == "BLOCKED" for result in results),
            "unknown": sum(result["status"] == "UNKNOWN" for result in results),
        },
    }
    write_json(output / "summary.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--no-local", action="store_true")
    parser.add_argument("--only", nargs="*", help="Run only named cases")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence" / "r1" / "harness")
    args = parser.parse_args()
    summary = run(local=not args.no_local, public=args.public, output=args.output, only=set(args.only or []))
    print(json.dumps(summary["counts"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
