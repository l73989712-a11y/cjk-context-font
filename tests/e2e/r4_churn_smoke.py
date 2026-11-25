"""R4 bounded repeated-mutation compatibility smoke, using real extension."""
from __future__ import annotations
import argparse,json,os,shutil,tempfile,time,statistics,subprocess,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES,EXTENSION,serve_directory,local_diagnostics,cdp_platform_fonts,write_json

CYCLES=12
N=60
ZH="这个视频真的很好看"
JA="日本語の動画を見ています"
EXPECTED={"zh-Hans":{"Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC"},
          "ja":{"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo"}}

def run(pw,name,exe,base,out):
    result={"browser":name,"status":"BLOCKED","cycles":[],"checks":{}}
    if not exe or not Path(exe).is_file():result["error"]="executable missing";return result
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r4-churn-"));ctx=None
    try:
        ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=exe,headless=False,chromium_sandbox=True,
             viewport={"width":1000,"height":720},args=[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"])
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(base+"/dynamic.html?cjkcf_test=1",wait_until="domcontentloaded",timeout=15000)
        page.locator("#ja[data-cjkcf-applied='1']").wait_for(state="attached",timeout=10000)
        result["status"]="FAIL"
        worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
        result["manifest"]=worker.evaluate("()=>chrome.runtime.getManifest().name")
        if result["manifest"]!="CJK Context Font":raise RuntimeError("unexpected worker")
        page.evaluate("""({n,ja,zh})=>{const root=document.querySelector('#dynamic');for(let i=0;i<n;i++){const p=document.createElement('p');p.dataset.expected=i%2?'ja':'zh-Hans';p.textContent=i%2?ja:zh;root.append(p)}}""",{"n":N,"ja":JA,"zh":ZH})
        condition="""n=>{const nodes=[...document.querySelectorAll('#dynamic>p')];return nodes.length===n&&nodes.every(e=>e.dataset.cjkcfApplied==='1'&&e.dataset.cjkcfLanguage===e.dataset.expected)}"""
        page.wait_for_function(condition,arg=N,timeout=10000)
        for i in range(CYCLES):
            start=time.perf_counter()
            page.evaluate("""({n,ja,zh})=>{
              const root=document.querySelector('#dynamic');
              // Remove 20, change every surviving text node, then append 20.
              for(let j=0;j<20;j++)root.firstElementChild.remove();
              for(const e of root.children){const j=e.dataset.expected==='ja';e.dataset.expected=j?'zh-Hans':'ja';e.firstChild.data=j?zh:ja}
              for(let j=0;j<20;j++){const p=document.createElement('p');p.dataset.expected=j%2?'ja':'zh-Hans';p.textContent=j%2?ja:zh;root.append(p)}
            }""",{"n":N,"ja":JA,"zh":ZH})
            page.wait_for_function(condition,arg=N,timeout=8000)
            latency=round((time.perf_counter()-start)*1000,2)
            page.wait_for_timeout(400)
            checks=page.evaluate("""()=>({count:document.querySelectorAll('#dynamic>p').length,correct:[...document.querySelectorAll('#dynamic>p')].filter(e=>e.dataset.cjkcfLanguage===e.dataset.expected&&e.dataset.cjkcfApplied==='1').length,wrappers:document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,ruby:document.querySelectorAll('#ruby[data-cjkcf-applied],#ruby [data-cjkcf-applied]').length})""")
            result["cycles"].append({"index":i+1,"latencyMs":latency,**checks})
        page.wait_for_timeout(1500)
        a=local_diagnostics(page) or {}
        page.wait_for_timeout(700)
        b=local_diagnostics(page) or {}
        result["diagnostics"]=b
        result["checks"]={
          "allCycles":len(result["cycles"])==CYCLES and all(x["count"]==x["correct"]==N and x["wrappers"]==x["ruby"]==0 for x in result["cycles"]),
          "queueDrained":b.get("queueLength")==b.get("pendingMutationRoots")==0,
          # diagnostics.js uses sparse event counters: missing key = zero events.
          # Require the counters object and error field, not a missing snapshot.
          "noDropsOrErrors":isinstance(b.get("counters"),dict) and b["counters"].get("queueDrops",0)==0 and b["counters"].get("errors",0)==0 and b.get("lastError")=="" and b.get("lastErrorAt")==0,
          "noContinuedScanning":a.get("counters",{}).get("scanRuns") is not None and a["counters"]["scanRuns"]==b.get("counters",{}).get("scanRuns"),
        }
        result["fonts"]={}
        for lang,allowed in EXPECTED.items():
            selector=f'#dynamic>p[data-expected="{lang}"]'
            fonts=cdp_platform_fonts(page,selector).get("fonts",[])
            names={f.get("familyName") for f in fonts if f.get("glyphCount",0)>0}
            result["fonts"][lang]=fonts
            result["checks"]["actual-"+lang]=bool(names) and names<=allowed
        worker.evaluate("()=>chrome.storage.sync.set({enabled:false})")
        page.wait_for_function("document.documentElement.dataset.cjkcfEnabled==='false' && !document.querySelector('[data-cjkcf-applied]')",timeout=10000)
        page.evaluate("""()=>{const p=document.createElement('p');p.textContent='日本語の動画';document.querySelector('#dynamic').append(p)}""")
        page.wait_for_timeout(1000)
        result["checks"]["offNoReapplication"]=page.locator('[data-cjkcf-applied]').count()==0
        result["medianLatencyMs"]=statistics.median(x["latencyMs"] for x in result["cycles"])
        result["maxLatencyMs"]=max(x["latencyMs"] for x in result["cycles"])
        result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
    except Exception as e:result["error"]=repr(e)
    finally:
        if ctx:ctx.close()
        shutil.rmtree(profile,ignore_errors=True)
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    result={"cyclesPerBrowser":CYCLES,"nodesPerCycle":N,"scope":"bounded local repeated mutation smoke, not a long-run public-site or memory benchmark",
            "head":subprocess.check_output(["git","-C",str(Path(__file__).resolve().parents[2]),"rev-parse","HEAD"],text=True).strip(),
            "contentBuildSha256":hashlib.sha256((EXTENSION/"content.js").read_bytes()).hexdigest(),"browsers":[]}
    with sync_playwright() as pw,serve_directory(FIXTURES) as base:
        for name,exe in (("chromium",os.environ.get("CHROMIUM_PATH")),("edge",r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")):
            r=run(pw,name,exe,base,args.output);result["browsers"].append(r);write_json(args.output/"churn.json",result)
            print(json.dumps({k:r.get(k) for k in ("browser","status","checks","medianLatencyMs","maxLatencyMs","error")}),flush=True)
    return 1 if any(r["status"]=="FAIL" for r in result["browsers"]) else 2 if any(r["status"]!="PASS" for r in result["browsers"]) else 0
if __name__=="__main__":raise SystemExit(main())
