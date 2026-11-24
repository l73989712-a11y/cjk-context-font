"""Bounded before/after probe for the R2 Niconico zero-coverage observation."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

from r1_harness import cdp_platform_fonts
from r2_quality_harness import launch_context
from playwright.sync_api import sync_playwright


URL = "https://www.nicovideo.jp/search/%E6%97%A5%E6%9C%AC%E8%AA%9E"


def probe_page(page, output: Path, label: str) -> dict:
    page.goto(URL, wait_until="domcontentloaded", timeout=30_000)
    page.wait_for_timeout(2_000)
    data = page.evaluate(
        """() => {
          const re = /[\\u3400-\\u4dbf\\u4e00-\\u9fff\\u3040-\\u30ff\\uac00-\\ud7af]/u;
          const rows = [];
          const walker = document.createTreeWalker(document.body || document, NodeFilter.SHOW_TEXT);
          while (walker.nextNode() && rows.length < 40) {
            const node = walker.currentNode;
            const text = (node.nodeValue || '').trim();
            const parent = node.parentElement;
            if (!parent || !re.test(text)) continue;
            const style = getComputedStyle(parent);
            const rect = parent.getBoundingClientRect();
            const visible = style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
            if (!visible) continue;
            const id = `r3-nico-${rows.length}`;
            parent.setAttribute('data-r3-sample', id);
            rows.push({
              id, text: text.slice(0, 160), tag: parent.tagName,
              classes: [...parent.classList].slice(0, 12),
              childNodes: parent.childNodes.length,
              applied: parent.dataset.cjkcfApplied === '1',
              language: parent.dataset.cjkcfLanguage || null,
              reason: parent.dataset.cjkcfReason || null,
              fontFamily: style.fontFamily,
              ancestorChain: (() => {
                const chain = [];
                let current = parent;
                while (current && chain.length < 6) {
                  chain.push({tag: current.tagName, id: current.id || null, classes: [...current.classList].slice(0, 8),
                    hidden: current.hidden, ariaHidden: current.getAttribute('aria-hidden'),
                    ignore: current.getAttribute('data-cjkcf-ignore')});
                  current = current.parentElement;
                }
                return chain;
              })(),
              outerHTML: parent.outerHTML.slice(0, 600),
            });
          }
          return {
            url: location.href, title: document.title, lang: document.documentElement.lang || null,
            bodyTextLength: (document.body?.innerText || '').length,
            appliedCount: document.querySelectorAll('[data-cjkcf-applied="1"]').length,
            candidateCount: rows.length, rows,
            adapterEnabled: document.documentElement.dataset.cjkcfEnabled || null,
          };
        }"""
    )
    for row in data["rows"]:
        row["cdp"] = cdp_platform_fonts(page, f'[data-r3-sample="{row["id"]}"]')
    page.evaluate("() => document.querySelectorAll('[data-r3-sample]').forEach(node => node.removeAttribute('data-r3-sample'))")
    try:
        path = output / f"{label}.png"
        page.screenshot(path=str(path), timeout=8_000)
        data["screenshot"] = str(path)
        data["screenshotStatus"] = "PASS"
    except Exception as exc:
        data["screenshotStatus"] = "BLOCKED"
        data["screenshotError"] = repr(exc)
    data["capturedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("evidence/r3/niconico-probe"))
    parser.add_argument("--mode", choices=("both", "off", "on"), default="both")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    profiles = [Path(tempfile.mkdtemp(prefix=f"cjkcf-r3-nico-{label}-")) for label in ("off", "on")]
    results = {}
    try:
        with sync_playwright() as playwright:
            cases = ((False, "off", profiles[0]), (True, "on", profiles[1]))
            if args.mode == "off":
                cases = (cases[0],)
            elif args.mode == "on":
                cases = (cases[1],)
            for extension, label, profile in cases:
                context = launch_context(playwright, profile, extension=extension)
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    results[label] = probe_page(page, args.output, label)
                    results[label]["serviceWorkers"] = [worker.url for worker in context.service_workers]
                    results[label]["extensionLoaded"] = any(worker.url.startswith("chrome-extension://") for worker in context.service_workers)
                finally:
                    context.close()
    finally:
        for profile in profiles:
            shutil.rmtree(profile, ignore_errors=True)
    summary = {"url": URL, "results": results, "comparison": {
        "offCandidateCount": results.get("off", {}).get("candidateCount"),
        "onCandidateCount": results.get("on", {}).get("candidateCount"),
        "offAppliedCount": results.get("off", {}).get("appliedCount"),
        "onAppliedCount": results.get("on", {}).get("appliedCount"),
        "fontFamiliesChanged": results.get("off", {}).get("rows", [])[:10] != results.get("on", {}).get("rows", [])[:10],
    }}
    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
