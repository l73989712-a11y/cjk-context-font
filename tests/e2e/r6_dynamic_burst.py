"""R6.2 isolated real-extension dynamic burst and streaming benchmark."""
import argparse,json,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r6_large_page_benchmark import EXT, fixture, server, INIT

SIBLINGS=3500
STREAM_N=12
CHANGES=2600
JA="日本語の動画を見ています"
ZH="这个视频真的很好看"
SETTLED="""() => {const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');return d.queueLength===0&&d.pendingMutationRoots===0&&!d.pendingCharacterTimers}"""
SNAP="""() => {const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');const nodes=[...document.querySelectorAll('#burst p')];return {total:nodes.length,correct:nodes.filter(e=>e.dataset.expected==='none'?!e.dataset.cjkcfApplied:e.dataset.cjkcfLanguage===e.dataset.expected&&e.dataset.cjkcfApplied==='1').length,diag:d,probe:{longtasks:window.__probe.longtasks,maxGapMs:window.__probe.maxGapMs},wrappers:document.querySelectorAll('[data-cjkcf-wrapper="1"]').length}}"""
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);args=ap.parse_args()
    result={"status":"INCOMPLETE","phases":{},"checks":{}}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r62-") as tmp:
            root=Path(tmp); f=root/"fixtures"; f.mkdir()
            (f/"index.html").write_text(fixture(20),encoding="utf-8")
            with server(f) as base,sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(root/"profile"),executable_path=args.chromium,headless=False,chromium_sandbox=True,args=["--no-first-run","--no-default-browser-check","--no-proxy-server",f"--disable-extensions-except={EXT}",f"--load-extension={EXT}"])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.add_init_script(f"({INIT})();")
                    page.goto(base+"/index.html?cjkcf_test=1",wait_until="domcontentloaded")
                    page.wait_for_function("document.querySelectorAll('main p[data-cjkcf-applied]').length===20")
                    def reset():
                        page.evaluate("()=>{window.__probe.longtasks=[];window.__probe.maxGapMs=0}")
                    def settled():
                        page.wait_for_timeout(650)
                        page.wait_for_function(SETTLED,timeout=40000)
                        page.wait_for_timeout(600)
                    def phase(name,started):
                        row=page.evaluate(SNAP);row["elapsedMs"]=round((time.perf_counter()-started)*1000,2);result["phases"][name]=row
                        print(json.dumps({"phase":name,"correct":row["correct"],"total":row["total"],"queueDrops":row["diag"].get("counters",{}).get("queueDrops",0),"maxGapMs":row["probe"]["maxGapMs"],"elapsedMs":row["elapsedMs"]}),flush=True);return row
                    page.evaluate("()=>{const b=document.createElement('section');b.id='burst';document.querySelector('main').append(b)}")
                    settled();reset();start=time.perf_counter()
                    page.evaluate("""({n,ja,zh})=>{const b=document.querySelector('#burst');const f=document.createDocumentFragment();for(let i=0;i<n;i++){const p=document.createElement('p');p.dataset.expected=i%2?'ja':'zh-Hans';p.textContent=i%2?ja:zh;f.append(p)}b.append(f)}""",{"n":SIBLINGS,"ja":JA,"zh":ZH})
                    settled();a=phase("siblingBurst",start);result["checks"]["allSiblings"]=a["correct"]==SIBLINGS
                    # Fresh full-root fixture makes the character mutation phase independent of baseline burst loss.
                    page.evaluate("""({n,ja,zh})=>{const b=document.querySelector('#burst');b.remove();const c=document.createElement('section');c.id='burst';for(let i=0;i<n;i++){const p=document.createElement('p');p.dataset.expected=i%2?'ja':'zh-Hans';p.textContent=i%2?ja:zh;c.append(p)}document.querySelector('main').append(c)}""",{"n":CHANGES,"ja":JA,"zh":ZH})
                    page.wait_for_function("""n=>document.querySelectorAll('#burst p[data-cjkcf-applied="1"]').length===n""",arg=CHANGES,timeout=30000)
                    settled();reset();start=time.perf_counter()
                    page.evaluate("""({ja,zh})=>{for(const [i,p] of [...document.querySelectorAll('#burst p')].entries()){const next=i%3===0?'none':i%2?'zh-Hans':'ja';p.dataset.expected=next;p.firstChild.data=next==='none'?'English only':next==='ja'?ja:zh}}""",{"ja":JA,"zh":ZH})
                    settled();b=phase("characterBurst",start);result["checks"]["allCharacterUpdates"]=b["correct"]==CHANGES
                    page.evaluate("""({n,ja})=>{document.querySelector('#burst').remove();const b=document.createElement('section');b.id='burst';for(let i=0;i<n;i++){const p=document.createElement('p');p.dataset.expected='ja';p.textContent=ja;b.append(p)}document.querySelector('main').append(b)}""",{"n":STREAM_N,"ja":JA})
                    page.wait_for_function("""n=>document.querySelectorAll('#burst p[data-cjkcf-applied="1"]').length===n""",arg=STREAM_N);settled();reset();start=time.perf_counter()
                    live=page.evaluate("""async ({zh})=>{const nodes=[...document.querySelectorAll('#burst p')];let seen=false;for(let i=0;i<36;i++){for(const p of nodes){p.dataset.expected='zh-Hans';p.firstChild.data=zh+' '+i}await new Promise(r=>setTimeout(r,80));if(i<35&&nodes.every(p=>p.dataset.cjkcfLanguage==='zh-Hans'))seen=true}return seen}""",{"zh":ZH})
                    settled();c=phase("stream",start);result["checks"]["streamUpdatesBeforeEnd"]=live;result["checks"]["streamFinal"]=c["correct"]==STREAM_N
                    result["checks"]["noDrops"]=c["diag"].get("counters",{}).get("queueDrops",0)==0
                    result["checks"]["noErrorsOrWrappers"]=not c["diag"].get("lastError") and all(x["wrappers"]==0 for x in result["phases"].values())
                    result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
                finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")},ensure_ascii=True),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
