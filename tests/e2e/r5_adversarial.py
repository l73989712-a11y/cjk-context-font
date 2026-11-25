"""Adversarial real-extension regression: live recognition mode and removal-only eligibility."""
from __future__ import annotations
import argparse,json,shutil,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES,serve_directory,write_json,local_diagnostics,cdp_platform_fonts
from r2_quality_harness import launch_context

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r5-review-"))
    result={"status":"FAIL","checks":{},"observations":{}}
    try:
        with sync_playwright() as pw,serve_directory(FIXTURES) as base:
            ctx=launch_context(pw,profile,extension=True)
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(base+"/r5_adversarial.html?cjkcf_test=1",wait_until="domcontentloaded")
                page.locator("#control[data-cjkcf-applied='1']").wait_for(state="attached",timeout=10000)
                worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                def setting(**values):
                    worker.evaluate("values=>chrome.storage.sync.set(values)",values)
                    page.wait_for_timeout(1500)
                def snap():
                    return page.evaluate("""()=>Object.fromEntries(['mode','complex','control'].map(id=>{const e=document.getElementById(id);return [id,{marked:e.dataset.cjkcfApplied==='1',language:e.dataset.cjkcfLanguage||null,font:getComputedStyle(e).fontFamily,text:e.textContent}]}))""")
                setting(ambiguousHan="none",recognitionMode="conservative")
                a=snap();result["observations"]["conservative"]=a
                result["checks"]["baselineConservative"]=not a["mode"]["marked"] and a["control"]["language"]=="ja"
                result["checks"]["baselineComplexSkipped"]=not a["complex"]["marked"]
                setting(recognitionMode="aggressive")
                b=snap();result["observations"]["aggressive"]=b
                result["checks"]["liveAggressive"]=b["mode"]["language"]=="ja"
                setting(recognitionMode="conservative")
                c=snap();result["observations"]["backConservative"]=c
                result["checks"]["liveConservativeRestores"]=not c["mode"]["marked"] and c["mode"]["font"]==a["mode"]["font"]
                page.locator("#rich").evaluate("e=>e.remove()")
                page.wait_for_timeout(1600)
                f=snap();result["observations"]["afterRemoval"]=f
                fonts=cdp_platform_fonts(page,"#complex").get("fonts",[])
                result["fonts"]=fonts
                result["checks"]["removalOnlyReclassifies"]=f["complex"]["language"]=="ja" and f["complex"]["marked"]
                result["checks"]["removalActualFont"]=bool(fonts) and {x["familyName"] for x in fonts if x.get("glyphCount",0)>0}=={"Noto Sans JP"}
                diag=local_diagnostics(page) or {}
                result["checks"]["stable"]=page.locator('[data-cjkcf-wrapper="1"]').count()==0 and diag.get("queueLength")==diag.get("pendingMutationRoots")==0 and diag.get("lastError")==""
            finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    finally:shutil.rmtree(profile,ignore_errors=True)
    result["status"]="PASS" if result["checks"] and all(result["checks"].values()) and not result.get("error") else "FAIL"
    write_json(args.output/"adversarial.json",result)
    print(json.dumps(result,ensure_ascii=True),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
