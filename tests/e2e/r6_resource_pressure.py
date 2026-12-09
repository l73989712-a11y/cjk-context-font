"""R6.3 isolated extreme DOM and transient backlog benchmark."""
import argparse,json,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r6_large_page_benchmark import EXT,fixture,server,INIT
N=20000
BURST=12000
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--only-transient",action="store_true");args=ap.parse_args()
    result={"status":"INCOMPLETE","phases":{},"checks":{}}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r63-") as tmp:
            root=Path(tmp);f=root/"fixtures";f.mkdir()
            (f/"large.html").write_text(fixture(N),encoding="utf-8")
            (f/"small.html").write_text(fixture(20),encoding="utf-8")
            with server(f) as base,sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(root/"profile"),executable_path=args.chromium,headless=False,chromium_sandbox=True,args=["--no-first-run","--no-default-browser-check","--no-proxy-server",f"--disable-extensions-except={EXT}",f"--load-extension={EXT}"])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page();page.add_init_script(f"({INIT})();")
                    cdp=ctx.new_cdp_session(page);cdp.send("Performance.enable")
                    def snap():
                        v=page.evaluate("""()=>({applied:document.querySelectorAll('main p[data-cjkcf-applied="1"]').length, total:document.querySelectorAll('main p').length, diag:JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}'),probe:{maxGapMs:window.__probe.maxGapMs,longtasks:window.__probe.longtasks},wrappers:document.querySelectorAll('[data-cjkcf-wrapper="1"]').length})""")
                        v["heap"]=cdp.send("Runtime.getHeapUsage")
                        v["domCounters"]=cdp.send("Memory.getDOMCounters")
                        return v
                    def settled():
                        page.wait_for_timeout(700)
                        page.wait_for_function("""()=>{const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');return d.queueLength===0&&d.pendingMutationRoots===0&&!d.pendingCharacterTimers}""",timeout=60000)
                        page.wait_for_timeout(500)
                    def save(name,t):
                        v=snap();v["elapsedMs"]=round((time.perf_counter()-t)*1000,2);result["phases"][name]=v
                        print(json.dumps({"phase":name,"applied":v["applied"],"total":v["total"],"queuePeak":v["diag"].get("queuePeak"),"maxGapMs":v["probe"]["maxGapMs"],"longestScanMs":v["diag"].get("longestScanMs"),"elapsedMs":v["elapsedMs"]}),flush=True);return v
                    if not args.only_transient:
                        t=time.perf_counter();page.goto(base+"/large.html?cjkcf_test=1",wait_until="domcontentloaded")
                        page.wait_for_function("document.querySelectorAll('main p[data-cjkcf-applied]').length===20000",timeout=90000)
                        settled();a=save("largeInitial",t);result["checks"]["largeCoverage"]=a["applied"]==N and a["wrappers"]==0
                        worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
                        page.evaluate("()=>{window.__probe.longtasks=[];window.__probe.maxGapMs=0}")
                        t=time.perf_counter();worker.evaluate("()=>chrome.storage.sync.set({enabled:false})")
                        page.wait_for_function("document.documentElement.dataset.cjkcfEnabled==='false'&&!document.querySelector('[data-cjkcf-applied]')",timeout=60000)
                        settled();a=save("largeDisable",t);result["checks"]["largeCleanup"]=a["applied"]==0
                        worker.evaluate("()=>chrome.storage.sync.set({enabled:true})")
                    page.goto(base+"/small.html?cjkcf_test=1",wait_until="domcontentloaded");page.wait_for_function("document.querySelectorAll('main p[data-cjkcf-applied]').length===20",timeout=15000)
                    settled();cdp.send("HeapProfiler.collectGarbage");save("smallBefore",time.perf_counter())
                    page.evaluate("()=>{window.__probe.longtasks=[];window.__probe.maxGapMs=0;const b=document.createElement('section');b.id='transient';document.querySelector('main').append(b)}")
                    settled()
                    page.evaluate("()=>{window.__probe.longtasks=[];window.__probe.maxGapMs=0}")
                    t=time.perf_counter()
                    page.evaluate("""n=>{const b=document.querySelector('#transient'),f=document.createDocumentFragment();for(let i=0;i<n;i++){const p=document.createElement('p');p.textContent='日本語の動画を見ます';f.append(p)}b.append(f)}""",BURST)
                    page.wait_for_function("""()=>{const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');return d.queueLength>1000}""",timeout=15000)
                    save("transientBacklog",t)
                    t=time.perf_counter();page.evaluate("""()=>{document.querySelector('#transient').remove();const b=document.createElement('section');b.id='survivors';for(let i=0;i<200;i++){const p=document.createElement('p');p.textContent='这个视频真的很好看';b.append(p)}document.querySelector('main').append(b)}""")
                    settled();cdp.send("HeapProfiler.collectGarbage");b=save("transientDrained",t)
                    result["checks"]["survivorCoverage"]=b["applied"]==b["total"]==220
                    result["checks"]["queuesDrained"]=b["diag"].get("queueLength")==b["diag"].get("pendingMutationRoots")==0 and not b["diag"].get("pendingCharacterTimers")
                    result["checks"]["noErrorsOrDrops"]=not b["diag"].get("lastError") and not b["diag"].get("counters",{}).get("queueDrops")
                    result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
                finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")},ensure_ascii=True),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
