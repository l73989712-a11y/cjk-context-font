"""R6 real-extension regression: interrupt a large scan and recover dynamic content."""
import argparse
import json
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r6_large_page_benchmark import EXT, fixture, server

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chromium", required=True)
    args = parser.parse_args()
    result = {"status": "FAIL", "checks": {}, "observations": {}}
    ctx = None
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r6-lifecycle-") as tmp:
            path = Path(tmp)
            fixture_dir = path / "fixtures"
            fixture_dir.mkdir()
            (fixture_dir / "index.html").write_text(fixture(20), encoding="utf-8")
            with server(fixture_dir) as base, sync_playwright() as pw:
                ctx = pw.chromium.launch_persistent_context(
                    user_data_dir=str(path / "profile"), executable_path=args.chromium,
                    headless=False, chromium_sandbox=True,
                    args=["--no-first-run", "--no-default-browser-check", "--no-proxy-server",
                          f"--disable-extensions-except={EXT}", f"--load-extension={EXT}"])
                try:
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(base + "/index.html?cjkcf_test=1", wait_until="domcontentloaded")
                    page.wait_for_function("document.querySelectorAll('p[data-cjkcf-applied]').length===20")
                    worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
                    def snapshot():
                        return page.evaluate("""() => ({
                            total: document.querySelectorAll('main p').length,
                            applied: document.querySelectorAll('main p[data-cjkcf-applied="1"]').length,
                            ja: document.querySelectorAll('main p[data-cjkcf-language="ja"]').length,
                            zh: document.querySelectorAll('main p[data-cjkcf-language="zh-Hans"]').length,
                            wrappers: document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,
                            diag: JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}')
                        })""")
                    page.evaluate("""() => {
                        const block=document.createElement('section'); block.id='large-dynamic';
                        for(let i=0;i<6000;i++){
                            const p=document.createElement('p');
                            p.textContent=i%2?'这个视频真的很好看':'日本語の動画を見ます';
                            block.append(p);
                        }
                        document.querySelector('main').append(block);
                    }""")
                    page.wait_for_function("""() => {
                        const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');
                        const n=document.querySelectorAll('#large-dynamic p[data-cjkcf-applied="1"]').length;
                        return d.queueLength>0 && n>0 && n<6000;
                    }""",timeout=15000)
                    result["observations"]["inFlight"] = snapshot()
                    result["checks"]["observedPartialScan"] = True
                    worker.evaluate("() => chrome.storage.sync.set({enabled:false})")
                    page.wait_for_function("""() => document.documentElement.dataset.cjkcfEnabled==='false'
                        && document.querySelectorAll('[data-cjkcf-applied="1"]').length===0""",timeout=15000)
                    page.wait_for_timeout(700)
                    off=snapshot(); result["observations"]["disabled"] = off
                    result["checks"]["disableClearsPendingWork"] = off["applied"]==0 and off["diag"].get("queueLength")==0
                    page.evaluate("""() => {
                        const block=document.querySelector('#large-dynamic');
                        block.firstChild.remove();
                        block.children[0].textContent='日本語の文章を読みます';
                        const p=document.createElement('p');p.textContent='这个视频真的很好看';block.append(p);
                    }""")
                    worker.evaluate("() => chrome.storage.sync.set({enabled:true})")
                    page.wait_for_function("""() => {
                        const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');
                        return d.queueLength===0 && d.pendingMutationRoots===0 &&
                        document.querySelectorAll('main p[data-cjkcf-applied="1"]').length===6020;
                    }""",timeout=30000)
                    on=snapshot(); result["observations"]["reEnabled"] = on
                    result["checks"]["completeCoverage"] = on["applied"]==on["total"]==6020
                    result["checks"]["languageCounts"] = on["ja"]==on["zh"]==3010
                    result["checks"]["safeDomAndNoErrors"] = on["wrappers"]==0 and not on["diag"].get("lastError")
                finally:
                    ctx.close()
    except Exception as exc:
        result["error"]=repr(exc)
    result["status"]="PASS" if result["checks"] and all(result["checks"].values()) and not result.get("error") else "FAIL"
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")},ensure_ascii=True))
    return 0 if result["status"]=="PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
