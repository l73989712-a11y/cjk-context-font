"""R5 real extension-page popup/options smoke. Not a toolbar-click test."""
from __future__ import annotations
import argparse,json,os,shutil,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION,FIXTURES,serve_directory,write_json

def run(pw,name,exe,base):
    result={"browser":name,"status":"BLOCKED","checks":{},"scope":"script-created extension popup window; not browser toolbar UI"}
    if not exe or not Path(exe).is_file():return result
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r5-popup-"));ctx=None
    try:
        ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=exe,headless=False,chromium_sandbox=True,
          viewport={"width":1000,"height":800},args=[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"])
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(base+"/dynamic.html?cjkcf_test=1",wait_until="domcontentloaded",timeout=15000)
        page.locator("#ja[data-cjkcf-applied='1']").wait_for(state="attached",timeout=10000)
        worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
        if worker.evaluate("()=>chrome.runtime.getManifest().name")!="CJK Context Font":raise RuntimeError("unexpected worker")
        origin=worker.url.rsplit("/",1)[0]
        result["status"]="FAIL"
        def popup():
            with ctx.expect_page(timeout=8000) as pending:
                worker.evaluate("()=>chrome.windows.create({url:chrome.runtime.getURL('popup.html'),type:'popup',width:420,height:650})")
            p=pending.value
            p.wait_for_url(origin+"/popup.html",timeout=8000)
            p.locator("#options").wait_for(state="visible",timeout=5000)
            return p
        for cycle in (1,2):
            p=popup()
            p.locator("#options").click(timeout=5000)
            deadline=time.monotonic()+8
            while time.monotonic()<deadline:
                if p.is_closed() and any(x.url.startswith(origin+"/options.html") for x in ctx.pages):break
                page.wait_for_timeout(200)
            result["checks"][f"popupClosed{cycle}"]=p.is_closed()
            result["checks"][f"optionsOpened{cycle}"]=any(x.url.startswith(origin+"/options.html") for x in ctx.pages)
            if not p.is_closed():p.close()
        result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
    except Exception as e:result["error"]=repr(e)
    finally:
        if ctx:ctx.close()
        shutil.rmtree(profile,ignore_errors=True)
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True);results=[]
    with sync_playwright() as pw,serve_directory(FIXTURES) as base:
        for name,exe in (("chromium",os.environ.get("CHROMIUM_PATH")),("edge",r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")):
            r=run(pw,name,exe,base);results.append(r);write_json(args.output/"popup-smoke.json",results);print(json.dumps(r),flush=True)
    return 0 if all(r["status"]=="PASS" for r in results) else 1 if any(r["status"]=="FAIL" for r in results) else 2
if __name__=="__main__":raise SystemExit(main())
