"""R6.6 real-extension settings storm and replacement-mode lifecycle."""
import argparse,json,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r6_large_page_benchmark import EXT,server

N=2400
JA="日本語の動画を見ます。"
ZH="这个视频真的很好看。"
MIX=JA+ZH

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);args=ap.parse_args()
    result={"status":"INCOMPLETE","phases":{},"checks":{}}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r66-") as tmp:
            root=Path(tmp);f=root/"fixtures";f.mkdir()
            html=['<!doctype html><meta charset="utf-8"><main>']
            for i in range(N):html.append('<p>'+ (JA if i%2==0 else ZH)+'</p>')
            html.append('<section id="mixed">'+''.join('<p>'+MIX+'</p>' for _ in range(40))+'</section><pre id="protected">'+MIX+'</pre></main>')
            (f/"index.html").write_text("".join(html),encoding="utf-8")
            with server(f) as base,sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(root/"profile"),executable_path=args.chromium,headless=False,chromium_sandbox=True,args=["--no-first-run","--no-default-browser-check","--no-proxy-server",f"--disable-extensions-except={EXT}",f"--load-extension={EXT}"])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(base+"/index.html?cjkcf_test=1",wait_until="domcontentloaded")
                    worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
                    def snapshot():
                        return page.evaluate("""()=>({enabled:document.documentElement.dataset.cjkcfEnabled,plain:document.querySelectorAll('main>p[data-cjkcf-applied="1"]').length,wrappers:document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,mixedText:[...document.querySelectorAll('#mixed p')].map(p=>p.textContent),protected:document.querySelector('#protected').outerHTML,diag:JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}')})""")
                    def settle(condition,timeout=45000):
                        page.wait_for_function(condition,polling=250,timeout=timeout)
                        page.wait_for_timeout(800)
                    def phase(name,start):
                        s=snapshot();s["elapsedMs"]=round((time.perf_counter()-start)*1000,2);result["phases"][name]=s
                        print(json.dumps({"phase":name,"enabled":s["enabled"],"plain":s["plain"],"wrappers":s["wrappers"],"cleanup":s["diag"].get("counters",{}).get("cleanupRuns",0),"elapsedMs":s["elapsedMs"]}),flush=True);return s
                    stable="""()=>{const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');return d.queueLength===0&&!d.pendingMutationRoots&&!d.pendingCharacterTimers}"""
                    t=time.perf_counter()
                    settle("""()=>document.querySelectorAll('main>p[data-cjkcf-applied="1"]').length===2400""")
                    settle(stable);a=phase("initialSafe",t)
                    result["checks"]["initialSafe"]=a["plain"]==N and a["wrappers"]==0
                    t=time.perf_counter()
                    worker.evaluate("()=>chrome.storage.sync.set({safeDomMode:false,segmentMixedText:true})")
                    settle("""()=>document.querySelectorAll('#mixed [data-cjkcf-wrapper="1"]').length>=40""")
                    settle(stable);b=phase("replacement",t)
                    result["checks"]["replacementCreated"]=b["wrappers"]>=40 and b["mixedText"]==[MIX]*40
                    t=time.perf_counter()
                    page.evaluate("""()=>{const section=document.querySelector('#mixed');for(let i=0;i<10;i++){section.firstElementChild.remove();const p=document.createElement('p');p.textContent='日本語の動画を見ます。这个视频真的很好看。';section.append(p)}}""")
                    settle("""()=>document.querySelectorAll('#mixed p').length===40&&[...document.querySelectorAll('#mixed p')].every(p=>p.querySelector('[data-cjkcf-wrapper="1"]'))""")
                    settle(stable);c=phase("replacementMutation",t)
                    result["checks"]["replacementMutationPreservesText"]=c["mixedText"]==[MIX]*40 and c["protected"]==a["protected"]
                    t=time.perf_counter()
                    # Force real storage changes faster than a large cleanup can complete.
                    for i in range(16):
                        worker.evaluate("v=>chrome.storage.sync.set(v)",{"enabled":i%2==0,"safeDomMode":i%3==0,"segmentMixedText":i%3!=0})
                        page.wait_for_timeout(25)
                    worker.evaluate("()=>chrome.storage.sync.set({enabled:false,safeDomMode:true,segmentMixedText:false})")
                    settle("""()=>document.documentElement.dataset.cjkcfEnabled==='false'&&!document.querySelector('[data-cjkcf-applied="1"],[data-cjkcf-wrapper="1"]')""")
                    settle(stable);off=phase("stormOff",t)
                    page.wait_for_timeout(1800);off2=phase("stormOffLater",t)
                    result["checks"]["finalOffStable"]=off2["plain"]==off2["wrappers"]==0 and off2["enabled"]=="false" and off2["diag"].get("counters",{}).get("cleanupRuns")==off["diag"].get("counters",{}).get("cleanupRuns")
                    result["checks"]["stormRestoresText"]=off2["mixedText"]==[MIX]*40 and off2["protected"]==a["protected"]
                    t=time.perf_counter();worker.evaluate("()=>chrome.storage.sync.set({enabled:true})")
                    settle("""()=>document.documentElement.dataset.cjkcfEnabled==='true'&&document.querySelectorAll('main>p[data-cjkcf-applied="1"]').length===2400""")
                    settle(stable);on=phase("safeAgain",t)
                    result["checks"]["safeAgain"]=on["plain"]==N and on["wrappers"]==0 and on["mixedText"]==[MIX]*40
                    result["checks"]["noErrorsOrDrops"]=not on["diag"].get("lastError") and not on["diag"].get("counters",{}).get("queueDrops")
                    result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
                finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")}),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
