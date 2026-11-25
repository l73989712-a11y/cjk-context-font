"""Small, predeclared same-machine R2/R3 latency/stability smoke benchmark."""
from __future__ import annotations
import argparse,json,os,shutil,statistics,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES,EXTENSION,serve_directory,local_diagnostics,write_json
from r3_font_comparison import ROOT,R2,metadata,sha

# Smoke guardrails, not a full statistical performance claim.
REPEATS=3
N=120
THRESHOLDS={"medianLatencyRatio":2.0,"latencyAllowanceMs":500,
            "medianMaxScanRatio":2.0,"maxScanAllowanceMs":20,
            "queueDrops":0,"wrappers":0,"rubyMarks":0}

def trial(pw,base,extension):
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r3-perf-"))
    ctx=None
    try:
        kwargs={"user_data_dir":str(profile),"headless":False,"chromium_sandbox":True,
                "viewport":{"width":1280,"height":720},
                "args":[f"--disable-extensions-except={extension}",f"--load-extension={extension}"]}
        if os.environ.get("CHROMIUM_PATH"):kwargs["executable_path"]=os.environ["CHROMIUM_PATH"]
        ctx=pw.chromium.launch_persistent_context(**kwargs)
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(base+"/dynamic.html?cjkcf_test=1",wait_until="domcontentloaded",timeout=15000)
        page.wait_for_function("document.querySelector('#ja')?.dataset.cjkcfApplied==='1'",timeout=15000)
        page.wait_for_timeout(500)
        before=local_diagnostics(page) or {}
        start=time.perf_counter()
        page.evaluate("n=>window.addDynamicItems(n)",N)
        page.wait_for_function("""n=>document.querySelectorAll('#dynamic p').length===n &&
          [...document.querySelectorAll('#dynamic p')].every((e,i)=>e.dataset.cjkcfLanguage===(i%2?'ja':'zh-Hans'))""",arg=N,timeout=12000)
        latency=(time.perf_counter()-start)*1000
        page.wait_for_timeout(1400)
        first=local_diagnostics(page) or {}
        page.wait_for_timeout(800)
        final=local_diagnostics(page) or {}
        counters=final.get("counters",{})
        checks={
          "correct120":page.locator('#dynamic [data-cjkcf-applied="1"]').count()==N,
          "noWrappers":page.locator('[data-cjkcf-wrapper="1"]').count()==0,
          "rubyProtected":page.locator('#ruby[data-cjkcf-applied],#ruby [data-cjkcf-applied]').count()==0,
          "queueDrained":final.get("queueLength")==final.get("pendingMutationRoots")==0,
          "noDropsOrErrors":bool(final) and counters.get("queueDrops",0)==0 and final.get("lastError")=="",
          "noContinuousScanning":first.get("counters",{}).get("scanRuns")==counters.get("scanRuns"),
        }
        return {"latencyMs":round(latency,2),"maxScanMs":final.get("longestScanMs"),
                "checks":checks,"before":before,"final":final}
    finally:
        if ctx:ctx.close()
        shutil.rmtree(profile,ignore_errors=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    result={"status":"FAIL","thresholds":THRESHOLDS,"repeats":REPEATS,"fixtureSha256":sha(FIXTURES/"dynamic.html"),"runs":{"r2":[],"r3":[]}}
    try:
        result["baseline"]=metadata(R2,R2/"dist/chromium");result["candidate"]=metadata(ROOT,EXTENSION)
        if not result["baseline"]["head"].startswith("f689217") or not all(f["match"] for k in ("baseline","candidate") for f in result[k]["files"].values()):
            raise RuntimeError("build/source mismatch")
        with sync_playwright() as pw,serve_directory(FIXTURES) as base:
            for i in range(REPEATS):
                order=[("r2",R2/"dist/chromium"),("r3",EXTENSION)]
                if i%2:order.reverse()
                for name,extension in order:
                    record=trial(pw,base,extension);result["runs"][name].append(record)
                    print(name,i+1,record["latencyMs"],record["maxScanMs"],all(record["checks"].values()),flush=True)
        med={name:{k:statistics.median(x[k] for x in rows) for k in ("latencyMs","maxScanMs")} for name,rows in result["runs"].items()}
        result["medians"]=med
        result["checks"]={
          "allFunctional":all(all(x["checks"].values()) for rows in result["runs"].values() for x in rows),
          "latencyWithinSmokeBudget":med["r3"]["latencyMs"]<=max(THRESHOLDS["medianLatencyRatio"]*med["r2"]["latencyMs"],med["r2"]["latencyMs"]+THRESHOLDS["latencyAllowanceMs"]),
          "maxScanWithinSmokeBudget":med["r3"]["maxScanMs"]<=max(THRESHOLDS["medianMaxScanRatio"]*med["r2"]["maxScanMs"],med["r2"]["maxScanMs"]+THRESHOLDS["maxScanAllowanceMs"])}
        result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
    except Exception as exc:result["error"]=repr(exc)
    write_json(args.output/"performance.json",result)
    print(json.dumps({k:result.get(k) for k in ("status","checks","medians","error")},ensure_ascii=True),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
