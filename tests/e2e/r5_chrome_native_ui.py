"""Investigate supported Chrome installation with PID-scoped native UI assistance.
No ordinary profile, policy change, --load-extension or sandbox bypass.
"""
from __future__ import annotations
import argparse,json,shutil,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r4_chrome_ui_smoke import CHROME,own_pids
from r1_harness import FIXTURES,EXTENSION,serve_directory,cdp_platform_fonts,write_json

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r5-chrome-ui-"))
    result={"status":"BLOCKED","profileIsolated":True,"removedPlaywrightDefault":"--disable-extensions","installation":"chrome://extensions Load unpacked"}
    try:
        with sync_playwright() as pw,serve_directory(FIXTURES) as base:
            ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=str(CHROME),headless=False,chromium_sandbox=True,
                ignore_default_args=["--disable-extensions"],viewport={"width":1000,"height":850})
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto("chrome://version",wait_until="domcontentloaded",timeout=10000)
                actual_profile=Path(page.locator("#profile_path").inner_text(timeout=5000))
                if not actual_profile.is_relative_to(profile):raise RuntimeError("profile mismatch")
                result["profileVerified"]=True
                cmd=page.locator("#command_line").inner_text(timeout=5000)
                result["launchChecks"]={"disableExtensionsAbsent":"--disable-extensions" not in cmd,"noSandboxAbsent":"--no-sandbox" not in cmd,"loadExtensionAbsent":"--load-extension" not in cmd}
                if not all(result["launchChecks"].values()):raise RuntimeError("launch flags do not match supported UI experiment")
                pids=own_pids(profile)
                if len(pids)!=1:raise RuntimeError("isolated browser ownership not unique")
                result["pid"]=next(iter(pids))
                page.goto("chrome://extensions",wait_until="domcontentloaded",timeout=10000)
                dev=page.locator("#devMode")
                dev.wait_for(state="visible",timeout=5000)
                if dev.get_attribute("aria-pressed")!="true" and dev.get_attribute("aria-checked")!="true":dev.click(timeout=3000)
                page.locator("#loadUnpacked").wait_for(state="visible",timeout=5000)
                print(json.dumps({"phase":"verified-install-ui","pid":result["pid"],"checks":result["launchChecks"],"folder":str(EXTENSION)}),flush=True)
                try:page.locator("#loadUnpacked").click(timeout=5000)
                except Exception as e:result["clickError"]=repr(e)
                print(json.dumps({"phase":"awaiting-native-chooser","pid":result["pid"]}),flush=True)
                worker=next((w for w in ctx.service_workers if w.url.startswith("chrome-extension://")),None)
                if worker is None:
                    try:worker=ctx.wait_for_event("serviceworker",timeout=90000)
                    except Exception:pass
                if not worker:result["reason"]="no extension worker in bounded supported UI attempt"
                else:
                    result["manifestName"]=worker.evaluate("()=>chrome.runtime.getManifest().name")
                    if result["manifestName"]!="CJK Context Font":raise RuntimeError("wrong worker")
                    result["status"]="FAIL"
                    page.goto(base+"/r4_layout_matrix.html?cjkcf_test=1",wait_until="domcontentloaded",timeout=15000)
                    page.locator("#ja[data-cjkcf-applied='1']").wait_for(state="attached",timeout=10000)
                    result["samples"]={}
                    for key,lang,family in [("ja","ja","Noto Sans JP"),("zh","zh-Hans","Microsoft YaHei UI")]:
                        e=page.locator("#"+key);fonts=cdp_platform_fonts(page,"#"+key).get("fonts",[])
                        result["samples"][key]={"language":e.get_attribute("data-cjkcf-language"),"fonts":fonts,"pass":e.get_attribute("data-cjkcf-language")==lang and {f.get("familyName") for f in fonts if f.get("glyphCount",0)>0}=={family}}
                    result["status"]="PASS" if all(r["pass"] for r in result["samples"].values()) else "FAIL"
            finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    finally:
        shutil.rmtree(profile,ignore_errors=True)
        write_json(args.output/"chrome-ui.json",result)
        print(json.dumps(result,ensure_ascii=True),flush=True)
    return 0 if result["status"]=="PASS" else 1 if result["status"]=="FAIL" else 2
if __name__=="__main__":raise SystemExit(main())
