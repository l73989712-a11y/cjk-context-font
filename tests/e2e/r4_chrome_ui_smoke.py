"""Chrome Stable supported Load unpacked UI smoke in a disposable profile.

The native chooser is touched only when its owning process is verified to be
the isolated Chrome browser. No registry changes, security flags or normal profile.
"""
from __future__ import annotations
import argparse, ctypes, json, os, shutil, subprocess, tempfile, threading, time
from ctypes import wintypes as W
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES, EXTENSION, serve_directory, cdp_platform_fonts, write_json

CHROME=Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
u=ctypes.windll.user32
CB=ctypes.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
u.GetWindow.argtypes=[W.HWND,W.UINT];u.GetWindow.restype=W.HWND
u.GetDlgCtrlID.argtypes=[W.HWND];u.GetDlgCtrlID.restype=ctypes.c_int
u.SendMessageTimeoutW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,ctypes.POINTER(ctypes.c_size_t)]
u.SendMessageTimeoutW.restype=W.LPARAM
def cls(hwnd):
    b=ctypes.create_unicode_buffer(256);u.GetClassNameW(hwnd,b,len(b));return b.value
def title(hwnd):
    b=ctypes.create_unicode_buffer(512);u.GetWindowTextW(hwnd,b,len(b));return b.value
def pid(hwnd):
    p=W.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(p));return p.value
def enum(parent=None):
    out=[]
    @CB
    def cb(h,l):out.append(h);return True
    if parent:u.EnumChildWindows(parent,cb,0)
    else:u.EnumWindows(cb,0)
    return out
def send(h,msg,w=0,l=0):
    result=ctypes.c_size_t()
    return bool(u.SendMessageTimeoutW(h,msg,w,l,2,1500,ctypes.byref(result)))
def own_pids(profile):
    # Match the exact disposable user-data-dir, not all Chrome processes.
    raw=subprocess.check_output(["powershell","-NoProfile","-NonInteractive","-Command",
       "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"],timeout=30)
    rows=json.loads(raw.decode("utf-8-sig",errors="replace") or "[]")
    if isinstance(rows,dict):rows=[rows]
    return {int(r["ProcessId"]) for r in rows if str(profile).lower() in (r.get("CommandLine") or "").lower() and "--type=" not in (r.get("CommandLine") or "")}
def choose(profile,result):
    try:
        allowed=own_pids(profile);result["verifiedBrowserCount"]=len(allowed)
        if len(allowed)!=1:result["reason"]="isolated browser ownership not unique";return
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            candidates=[]
            for h in enum():
                if cls(h)!="#32770" or not u.IsWindowVisible(h):continue
                owner=u.GetWindow(h,4)
                if not owner or pid(owner) not in allowed:continue
                candidates.append(h)
            if len(candidates)>1:
                result["reason"]="multiple owned native dialogs";return
            for h in candidates:
                children=enum(h)
                edits=[x for x in children if cls(x)=="Edit" and u.IsWindowVisible(x) and u.IsWindowEnabled(x)]
                buttons=[x for x in children if cls(x)=="Button" and u.GetDlgCtrlID(x)==1 and u.IsWindowVisible(x) and u.IsWindowEnabled(x)]
                result["dialog"]={"title":title(h),"editCount":len(edits),"okCount":len(buttons)}
                if len(edits)!=1 or len(buttons)!=1:
                    result["reason"]="native chooser controls not uniquely identified";return
                buf=ctypes.create_unicode_buffer(str(EXTENSION.resolve()))
                if not send(edits[0],0x000C,0,ctypes.addressof(buf)):
                    result["reason"]="folder field rejected input";return
                result["submitted"]=send(buttons[0],0x00F5)
                return
            time.sleep(.2)
        result["reason"]="verified native chooser not found"
    except Exception as e:result["error"]=repr(e)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r4-chrome-ui-"));result={"status":"BLOCKED","installation":"chrome://extensions developer mode / Load unpacked","chooser":{},"profileIsolated":True}
    ctx=None
    try:
        with sync_playwright() as pw,serve_directory(FIXTURES) as base:
            ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=str(CHROME),headless=False,chromium_sandbox=True,
                ignore_default_args=["--disable-extensions"],viewport={"width":1000,"height":850})
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto("chrome://version",wait_until="domcontentloaded",timeout=10000)
                actual_profile=page.locator("#profile_path").inner_text(timeout=5000)
                if not Path(actual_profile).is_relative_to(profile):raise RuntimeError("profile mismatch")
                result["profileVerified"]=True
                command_line=page.locator("#command_line").inner_text(timeout=5000)
                if "--disable-extensions" in command_line or "--no-sandbox" in command_line:
                    raise RuntimeError("unexpected browser launch flags")
                page.goto("chrome://extensions",wait_until="domcontentloaded",timeout=10000)
                page.locator("#devMode").wait_for(state="visible",timeout=5000)
                if page.locator("#devMode").get_attribute("aria-pressed")!="true" and page.locator("#devMode").get_attribute("aria-checked")!="true":
                    page.locator("#devMode").click(timeout=3000)
                page.locator("#loadUnpacked").wait_for(state="visible",timeout=5000)
                t=threading.Thread(target=choose,args=(profile,result["chooser"]),daemon=True);t.start()
                try:page.locator("#loadUnpacked").click(timeout=5000)
                except Exception as e:result["clickError"]=repr(e)
                t.join(15)
                worker=next((w for w in ctx.service_workers if w.url.startswith("chrome-extension://")),None)
                if worker is None:
                    try:worker=ctx.wait_for_event("serviceworker",timeout=6000)
                    except Exception:pass
                if not worker:
                    result["reason"]="no extension worker after supported UI attempt";return result,args
                result["manifestName"]=worker.evaluate("()=>chrome.runtime.getManifest().name")
                if result["manifestName"]!="CJK Context Font":raise RuntimeError("wrong extension")
                page.goto(base+"/r4_layout_matrix.html?cjkcf_test=1",wait_until="domcontentloaded",timeout=15000)
                page.locator("#ja[data-cjkcf-applied='1']").wait_for(state="attached",timeout=10000)
                result["samples"]={}
                for key,lang,allowed in [("ja","ja","Noto Sans JP"),("zh","zh-Hans","Microsoft YaHei UI")]:
                    e=page.locator("#"+key);fonts=cdp_platform_fonts(page,"#"+key).get("fonts",[])
                    result["samples"][key]={"language":e.get_attribute("data-cjkcf-language"),"fonts":fonts,"pass":e.get_attribute("data-cjkcf-language")==lang and {f.get("familyName") for f in fonts if f.get("glyphCount",0)>0}=={allowed}}
                result["status"]="PASS" if all(r["pass"] for r in result["samples"].values()) else "FAIL"
            finally:ctx.close();ctx=None
    except Exception as e:result["error"]=repr(e)
    finally:
        if ctx:
            try:ctx.close()
            except Exception:pass
        shutil.rmtree(profile,ignore_errors=True)
        write_json(args.output/"chrome-ui.json",result)
        print(json.dumps(result,ensure_ascii=True),flush=True)
    return result,args
if __name__=="__main__":
    r,_=main();raise SystemExit(0 if r["status"]=="PASS" else 1 if r["status"]=="FAIL" else 2)
