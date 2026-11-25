"""Real-extension regression for stale safe-DOM markers after subtree updates."""
from __future__ import annotations
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES, serve_directory, local_diagnostics, write_json
from r2_quality_harness import launch_context

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="cjkcf-r3-mutation-"))
    result = {"cases": {}, "status": "FAIL"}
    try:
        with sync_playwright() as pw, serve_directory(FIXTURES) as base:
            ctx = launch_context(pw, profile, extension=True)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(base + "/dynamic.html?cjkcf_test=1")
                page.wait_for_function("document.querySelector('#ja')?.dataset.cjkcfApplied === '1'", timeout=15000)
                page.evaluate("""() => {
                  const root = document.createElement('section'); root.id = 'r3-mutations';
                  for (const id of ['remove-only','rich-child','latin-wbr','normal-update']) {
                    const node = document.createElement('span'); node.id = id;
                    node.textContent = '日本語テスト';
                    if (id === 'latin-wbr') { node.append(document.createElement('wbr'), document.createTextNode('動画')); }
                    root.append(node);
                  }
                  document.body.append(root);
                }""")
                page.wait_for_function("""() => [...document.querySelectorAll('#r3-mutations > span')].every(e => e.dataset.cjkcfLanguage === 'ja')""", timeout=15000)
                page.evaluate("""() => {
                  document.querySelector('#remove-only').firstChild.remove();
                  const rich = document.createElement('strong'); rich.textContent = '这个视频';
                  document.querySelector('#rich-child').append(rich);
                  const wbr = document.querySelector('#latin-wbr');
                  wbr.firstChild.data = 'English';
                  wbr.lastChild.data = 'text';
                  document.querySelector('#normal-update').firstChild.data = '这个视频真的很好看';
                }""")
                page.wait_for_timeout(2400)
                snapshot = page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#r3-mutations > span')].map(e => [e.id, {applied:e.dataset.cjkcfApplied === '1',language:e.dataset.cjkcfLanguage || null,classes:[...e.classList],text:e.textContent,childLanguage:e.querySelector('strong')?.dataset.cjkcfLanguage || null}]))""")
                checks = {
                    "remove-only": not snapshot["remove-only"]["applied"] and not snapshot["remove-only"]["classes"],
                    "rich-child": not snapshot["rich-child"]["applied"] and snapshot["rich-child"]["childLanguage"] == "zh-Hans",
                    "latin-wbr": not snapshot["latin-wbr"]["applied"] and not snapshot["latin-wbr"]["classes"],
                    "normal-update": snapshot["normal-update"]["language"] == "zh-Hans",
                }
                result["cases"] = {k: {"pass": v, "observed": snapshot[k]} for k,v in checks.items()}
                diag = local_diagnostics(page) or {}
                result["diagnostics"] = diag
                result["wrapperCount"] = page.locator('[data-cjkcf-wrapper="1"]').count()
                result["rubyWrappers"] = page.locator('#ruby [data-cjkcf-wrapper="1"]').count()
                result["status"] = "PASS" if all(checks.values()) and result["wrapperCount"] == result["rubyWrappers"] == 0 and diag.get("queueLength") == 0 else "FAIL"
            finally:
                ctx.close()
    except Exception as exc:
        result["error"] = repr(exc)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
        write_json(args.output / "mutation-regression.json", result)
    print(json.dumps({"status":result["status"],"cases":{k:v["pass"] for k,v in result["cases"].items()},"error":result.get("error")}, ensure_ascii=True))
    return 0 if result["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
