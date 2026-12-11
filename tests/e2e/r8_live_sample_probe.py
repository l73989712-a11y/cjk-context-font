"""R8 bounded live-page sample probe.

Opens a small, explicit list of public pages in an isolated profile with the
packed extension loaded, waits for the content script queue to drain, and
records what was applied: per-language counts, short samples with reason and
confidence, the computed font stack, and pure-Han items marked as Japanese or
Korean (the usual false-positive shape). Only labels, counts, shortened text
and numeric diagnostics are written; no cookies or profile data are kept.

Live pages are inherently unstable; a timeout or blocked page is reported as
`status: SKIP` for that case instead of failing the whole run.
"""

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION
from r3_site_evidence import diagnostics

PRESETS = {
    "bilibili-search": "https://search.bilibili.com/all?keyword=%E6%97%A5%E6%9C%AC%E8%AA%9E",
    "bilibili-video": "https://www.bilibili.com/video/BV1GJ411x7h7",
    "niconico-search": "https://www.nicovideo.jp/search/%E6%97%A5%E6%9C%AC%E8%AA%9E",
    "youtube-search": "https://www.youtube.com/results?search_query=%E6%97%A5%E6%9C%AC%E8%AA%9E",
    "nhk-news": "https://www3.nhk.or.jp/news/",
    "cookpad-search": "https://cookpad.com/search/%E5%8D%B5",
    "zenn": "https://zenn.dev/",
    "naver": "https://www.naver.com/",
}

COLLECT = r"""() => {
  const nodes = [...document.querySelectorAll('[data-cjkcf-applied="1"]')];
  const counts = {ja: 0, "zh-Hans": 0, "zh-Hant": 0, ko: 0, other: 0};
  const reasons = {};
  const samples = [];
  const minority = {};
  const suspicious = [];
  const kana = /[\u3040-\u30ff]/u;
  const hangul = /[\uac00-\ud7af]/u;
  const han = /[\u3400-\u4dbf\u4e00-\u9fff]/u;
  const pureHan = {total: 0, ja: 0, ko: 0, examples: []};
  for (const el of nodes) {
    const language = el.dataset.cjkcfLanguage || "other";
    counts[language] = (counts[language] ?? 0) + 1;
    const reason = el.dataset.cjkcfReason || "none";
    reasons[reason] = (reasons[reason] ?? 0) + 1;
    if (samples.length < 24) {
      samples.push({
        text: (el.textContent || "").trim().slice(0, 40),
        language,
        reason: el.dataset.cjkcfReason || null,
        confidence: Number(el.dataset.cjkcfConfidence || 0),
        font: getComputedStyle(el).fontFamily.slice(0, 90)
      });
    }
    if (language !== "zh-Hans") {
      minority[language] = (minority[language] ?? 0) + 1;
      if (minority[language] <= 5) {
        suspicious.push({
          kind: "sample",
          text: (el.textContent || "").trim().slice(0, 40),
          language,
          reason: el.dataset.cjkcfReason || null
        });
      }
    }
    const text = (el.textContent || "").trim();
    if (text.length > 0 && han.test(text) && !kana.test(text) && !hangul.test(text)) {
      pureHan.total += 1;
      if (language === "ja") pureHan.ja += 1;
      if (language === "ko") pureHan.ko += 1;
      if ((language === "ja" || language === "ko") && pureHan.examples.length < 8) {
        pureHan.examples.push({
          text: text.slice(0, 30), language, reason: el.dataset.cjkcfReason || null
        });
      }
      if (text.length <= 24 && (language === "ja" || language === "ko")) {
        suspicious.push({kind: "pure-han", text, language, reason: el.dataset.cjkcfReason || null});
      }
    }
  }
  const raw = document.documentElement.dataset.cjkcfR1Diagnostics;
  return {
    appliedCount: nodes.length,
    counts,
    reasons,
    samples,
    suspicious: suspicious.slice(0, 12),
    pureHan,
    diagnostics: raw ? JSON.parse(raw) : null,
    bodyTextLength: (document.body?.innerText || "").length,
    title: document.title.slice(0, 60)
  };
}"""


def settle(worker, timeout_ms=20000):
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        payload = diagnostics(worker).get("diagnostics") or {}
        if payload.get("queueLength") == 0 and payload.get("pendingMutationRoots") == 0:
            return True
        time.sleep(0.3)
    return False


def probe(pw, output, label, url, executable, settle_ms=2500, scrolls=0):
    profile = Path(tempfile.mkdtemp(prefix="cjkcf-r8-profile-"))
    ctx = None
    record = {"label": label, "status": "SKIP", "url": url}
    try:
        ctx = pw.chromium.launch_persistent_context(
            str(profile), executable_path=executable, headless=False, chromium_sandbox=True,
            viewport={"width": 1366, "height": 900},
            args=[
                "--no-first-run", "--no-default-browser-check",
                f"--disable-extensions-except={EXTENSION}", f"--load-extension={EXTENSION}",
            ],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        started = time.perf_counter()
        response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
        record["httpStatus"] = getattr(response, "status", None)
        page.wait_for_timeout(1200)
        challenge = page.evaluate("""() => {
          const title = (document.title || '').toLowerCase();
          const text = (document.body?.innerText || '').slice(0, 3000).toLowerCase();
          return !!document.querySelector('#challenge-running,#cf-challenge-running,.cf-browser-verification') ||
            ((title.includes('just a moment') || text.includes('正在进行安全验证') ||
              text.includes('checking your browser')) && text.includes('cloudflare'));
        }""")
        if (record["httpStatus"] and record["httpStatus"] >= 400) or challenge:
            record["note"] = "HTTP error or security challenge; target page not observed"
            page.screenshot(path=str(output / f"{label}.png"), full_page=False)
            return record
        if not ctx.service_workers:
            ctx.wait_for_event("serviceworker", timeout=10000)
        worker = ctx.service_workers[0] if ctx.service_workers else None
        if not settle(worker):
            record["status"] = "SKIP"
            record["note"] = "diagnostics queue never drained"
            return record
        page.wait_for_timeout(settle_ms)
        for _ in range(scrolls):
            page.mouse.wheel(0, 900)
            page.wait_for_timeout(700)
        if scrolls:
            settle(worker, timeout_ms=12000)
            page.wait_for_timeout(600)
        data = page.evaluate(COLLECT)
        data["diagnostics"] = diagnostics(worker).get("diagnostics")
        record.update(data)
        record["scrolls"] = scrolls
        record["elapsedMs"] = round((time.perf_counter() - started) * 1000, 1)
        record["status"] = "PASS" if data.get("appliedCount", 0) > 0 else "SKIP"
        page.screenshot(path=str(output / f"{label}.png"), full_page=False)
        return record
    except Exception as error:  # live pages fail in many benign ways
        record["status"] = "SKIP"
        record["note"] = repr(error)[:200]
        return record
    finally:
        if ctx:
            ctx.close()
        shutil.rmtree(profile, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--preset", action="append", choices=sorted(PRESETS), default=[])
    parser.add_argument("--url", action="append", default=[])
    parser.add_argument("--settle-ms", type=int, default=2500)
    parser.add_argument("--scroll", type=int, default=0,
                        help="wheel down N times before collecting (lazy comments/feeds)")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    targets = [(name, PRESETS[name]) for name in args.preset] + [
        (f"custom-{index}", url) for index, url in enumerate(args.url, start=1)
    ]
    if not targets:
        targets = [(name, PRESETS[name]) for name in ("bilibili-search",)]
    summary = {"generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cases": []}
    with sync_playwright() as pw:
        for label, url in targets:
            summary["cases"].append(
                probe(pw, args.output, label, url, args.chromium, args.settle_ms, args.scroll)
            )
    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    parsed = [
        {
            "label": case["label"],
            "status": case["status"],
            "applied": case.get("appliedCount"),
            "counts": case.get("counts"),
            "pureHan": case.get("pureHan"),
            "suspicious": len(case.get("suspicious") or []),
            "note": case.get("note"),
        }
        for case in summary["cases"]
    ]
    print(json.dumps(parsed, ensure_ascii=False), flush=True)
    return 0 if any(case["status"] == "PASS" for case in parsed) else 1


if __name__ == "__main__":
    raise SystemExit(main())
