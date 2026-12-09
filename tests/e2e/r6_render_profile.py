"""R6.4 controlled renderer profiling, sparse polling, isolated Chromium."""
import argparse,json,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r6_large_page_benchmark import EXT,fixture,server,INIT

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);ap.add_argument("--size",type=int,default=8000);args=ap.parse_args()
    result={"status":"INCOMPLETE","size":args.size,"runs":[]}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r64-") as tmp:
            root=Path(tmp);f=root/"fixtures";f.mkdir()
            (f/"large.html").write_text(fixture(args.size),encoding="utf-8")
            with server(f) as base,sync_playwright() as pw:
                for on in (False,True):
                    flags=["--no-first-run","--no-default-browser-check","--no-proxy-server"]
                    if on:flags.extend([f"--disable-extensions-except={EXT}",f"--load-extension={EXT}"])
                    ctx=pw.chromium.launch_persistent_context(str(root/("on" if on else "off")),executable_path=args.chromium,headless=False,chromium_sandbox=True,viewport={"width":1280,"height":720},args=flags)
                    try:
                        page=ctx.pages[0] if ctx.pages else ctx.new_page();page.add_init_script(f"({INIT})();")
                        cdp=ctx.new_cdp_session(page);cdp.send("Performance.enable")
                        def metrics():return {m["name"]:m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
                        before=metrics();t=time.perf_counter()
                        page.goto(base+"/large.html?cjkcf_test=1",wait_until="domcontentloaded")
                        dom_ms=(time.perf_counter()-t)*1000
                        if on:
                            page.wait_for_function("""n=>{const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');return d.queueLength===0&&d.managedElements===n}""",arg=args.size,polling=500,timeout=120000)
                        else:page.wait_for_timeout(750)
                        settle_ms=(time.perf_counter()-t)*1000
                        after=metrics()
                        row=page.evaluate("""()=>({applied:document.querySelectorAll('p[data-cjkcf-applied="1"]').length,ja:document.querySelectorAll('p[data-cjkcf-language="ja"]').length,zh:document.querySelectorAll('p[data-cjkcf-language="zh-Hans"]').length,wrappers:document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,diag:JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'null'),probe:{count:window.__probe.longtasks.length,maxGapMs:window.__probe.maxGapMs,maxLongTaskMs:Math.max(0,...window.__probe.longtasks.map(x=>x.duration))}})""")
                        keys=["RecalcStyleCount","RecalcStyleDuration","LayoutCount","LayoutDuration","ScriptDuration","TaskDuration","JSHeapUsedSize"]
                        row.update({"extension":on,"domMs":round(dom_ms,2),"settleMs":round(settle_ms,2),"metrics":{k:round(after[k]-before.get(k,0),6) for k in keys if k in after}})
                        result["runs"].append(row)
                        print(json.dumps({k:row[k] for k in ("extension","applied","ja","zh","settleMs","metrics","probe")}),flush=True)
                    finally:ctx.close()
        result["status"]="PASS" if len(result["runs"])==2 and result["runs"][1]["applied"]==args.size and result["runs"][1]["ja"]==result["runs"][1]["zh"]==args.size//2 and result["runs"][1]["wrappers"]==0 else "FAIL"
    except Exception as e:result["error"]=repr(e)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"error":result.get("error")}),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
