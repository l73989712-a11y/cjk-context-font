"""R6 streaming write amplification and repeated transient DOM churn."""
import argparse,json,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r6_large_page_benchmark import EXT,fixture,server
N=80
CYCLES=12

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);args=ap.parse_args()
    result={"status":"INCOMPLETE","checks":{},"cycles":[]}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-write-churn-") as tmp:
            root=Path(tmp);f=root/"fixtures";f.mkdir()
            (f/"index.html").write_text(fixture(N),encoding="utf-8")
            with server(f) as base,sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(root/"profile"),executable_path=args.chromium,headless=False,chromium_sandbox=True,args=["--no-first-run","--no-default-browser-check","--no-proxy-server",f"--disable-extensions-except={EXT}",f"--load-extension={EXT}"])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page();page.goto(base+"/index.html?cjkcf_test=1",wait_until="domcontentloaded")
                    cdp=ctx.new_cdp_session(page)
                    page.wait_for_function("""n=>document.querySelectorAll('main p[data-cjkcf-applied="1"]').length===n""",arg=N,polling=250,timeout=20000)
                    page.evaluate("""()=>{window.attrCounts={};new MutationObserver(rs=>{for(const r of rs){const k=r.attributeName;if(r.target.tagName==='P'&&(k==='class'||k==='lang'||k.startsWith('data-cjkcf-')))window.attrCounts[k]=(window.attrCounts[k]||0)+1}}).observe(document.querySelector('main'),{attributes:true,subtree:true})}""")
                    def settled():
                        page.wait_for_timeout(500)
                        page.wait_for_function("""()=>{const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');return d.queueLength===0&&d.pendingMutationRoots===0&&!d.pendingCharacterTimers}""",polling=250,timeout=30000)
                    def collect():
                        cdp.send("HeapProfiler.collectGarbage")
                        return {"heap":cdp.send("Runtime.getHeapUsage"),"dom":cdp.send("Memory.getDOMCounters")}
                    result["before"]=collect()
                    # Same classification across each update; no need to change font classes.
                    for k in range(8):
                        page.evaluate("""k=>{for(const [i,p] of [...document.querySelectorAll('main p')].entries())p.firstChild.data=(i%2===0?'日本語の動画を見ます。':'这个视频真的很好看。')+k}""",k)
                        settled()
                    result["streamAttrs"]=page.evaluate("()=>({...window.attrCounts})")
                    result["checks"]["streamCorrect"]=page.evaluate("""()=>[...document.querySelectorAll('main p')].every((p,i)=>p.dataset.cjkcfLanguage===(i%2===0?'ja':'zh-Hans'))""")
                    # The first text edit may legitimately change classification evidence;
                    # subsequent equivalent updates should not recreate all attributes.
                    result["checks"]["boundedRedundantWrites"]=sum(result["streamAttrs"].values()) <= 2400
                    print(json.dumps({"phase":"stream","attributes":result["streamAttrs"]}),flush=True)
                    for k in range(CYCLES):
                        page.evaluate("""()=>{const b=document.createElement('section');b.id='temp';const f=document.createDocumentFragment();for(let i=0;i<1800;i++){const p=document.createElement('p');p.textContent='日本語の動画を見ます。';f.append(p)}b.append(f);document.querySelector('main').append(b)}""")
                        page.wait_for_timeout(180)
                        page.evaluate("()=>document.querySelector('#temp').remove()")
                        settled()
                        diag=page.evaluate("""()=>JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}')""")
                        row={"cycle":k+1,"diag":diag,"resources":collect(),"correct":page.locator('main p[data-cjkcf-applied="1"]').count()}
                        result["cycles"].append(row)
                        print(json.dumps({"cycle":k+1,"nodes":row["resources"]["dom"]["nodes"],"heap":row["resources"]["heap"]["usedSize"],"pending":diag["queueLength"],"correct":row["correct"]}),flush=True)
                    result["checks"]["allCyclesDrained"]=all(x["diag"]["queueLength"]==x["diag"]["pendingMutationRoots"]==0 and not x["diag"].get("pendingCharacterTimers") for x in result["cycles"])
                    result["checks"]["retainedCoverage"]=all(x["correct"]==N for x in result["cycles"])
                    result["checks"]["noErrorsDrops"]=all(not x["diag"].get("lastError") and not x["diag"].get("counters",{}).get("queueDrops") for x in result["cycles"])
                    result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
                finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")}),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
