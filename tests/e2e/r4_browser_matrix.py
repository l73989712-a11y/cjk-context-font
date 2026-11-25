"""R4 local cross-browser / font-family / reversible layout evidence.

All profiles disposable. Stock browser refusal to load unpacked extensions is
reported as BLOCKED, not bypassed. No OS font or policy changes.
"""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES, EXTENSION, serve_directory, cdp_platform_fonts, write_json

ROOT=Path(__file__).resolve().parents[2]
EXPECTED={
 "ja":("ja","Noto Sans JP",{"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo"}),
 "zh":("zh-Hans","Microsoft YaHei UI",{"Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC"}),
 "hant":("zh-Hant","Microsoft JhengHei UI",{"Microsoft JhengHei UI","Microsoft JhengHei","Noto Sans CJK TC","Source Han Sans TC"}),
 "ko":("ko","Noto Sans KR",{"Noto Sans KR","Noto Sans CJK KR","Malgun Gothic"}),
 "ja-serif":("ja","Noto Serif JP",{"Noto Serif JP","Noto Serif CJK JP","Yu Mincho","MS PMincho","MS Mincho"}),
 "zh-serif":("zh-Hans","Noto Serif CJK SC",{"Noto Serif CJK SC","Source Han Serif SC","SimSun"}),
 "wrap":("ja","Noto Sans JP",{"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo"}),
 "link":("ja","Noto Sans JP",{"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo"}),
}
IDS=list(EXPECTED)+["ruby","input"]
MISSING="CJKCF_R4_Nonexistent_Family_6d4512"
def first(stack):return stack.split(",",1)[0].strip().strip('"').strip("'")
def actual(row):return {f.get("familyName") for f in row["fonts"] if f.get("glyphCount",0)>0}
def snapshot(page):
    return page.evaluate("""ids=>Object.fromEntries(ids.map(id=>{
      const e=document.getElementById(id), s=getComputedStyle(e), b=e.getBoundingClientRect();
      const range=document.createRange();range.selectNodeContents(e);
      const rects=[...range.getClientRects()];
      return [id,{text:e.textContent,value:e.value||null,children:[...e.childNodes].map(n=>[n.nodeType,n.localName||null,n.textContent]),
        marked:e.dataset.cjkcfApplied==='1',language:e.dataset.cjkcfLanguage||null,
        font:s.fontFamily,size:s.fontSize,lineHeight:s.lineHeight,style:s.fontStyle,
        rect:{width:b.width,height:b.height},scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,
        rangeOutsideHorizontal:rects.some(r=>r.left<b.left-2||r.right>b.right+2)}]
    }))""",IDS)
def capture(page,out,label):
    rows=snapshot(page)
    for id in EXPECTED:
        rows[id]["fonts"]=cdp_platform_fonts(page,"#"+id).get("fonts",[])
    try:
        page.screenshot(path=str(out/(label+".png")),timeout=5000)
        screenshot="PASS"
    except Exception as e:screenshot=repr(e)
    return {"rows":rows,"screenshotCapture":screenshot,"wrappers":page.locator('[data-cjkcf-wrapper="1"]').count()}
def run(pw,name,exe,url,out,viewport=None):
    viewport=viewport or {"width":1000,"height":900}
    result={"browser":name,"executable":str(exe),"viewport":viewport,"status":"BLOCKED","visualReview":"UNKNOWN"}
    if not exe or not Path(exe).is_file():
        result["reason"]="executable unavailable";return result
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r4-browser-"));ctx=None
    try:
        ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=str(exe),headless=False,chromium_sandbox=True,
            viewport=viewport,device_scale_factor=1,
            args=[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"])
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        cdp=ctx.new_cdp_session(page)
        try:result["version"]=cdp.send("Browser.getVersion")
        finally:cdp.detach()
        page.goto(url,wait_until="domcontentloaded",timeout=15000)
        try:page.wait_for_function("document.querySelector('#ja')?.dataset.cjkcfApplied==='1'",timeout=8000)
        except Exception:
            result["reason"]="unpacked extension did not apply to fixed page"
            result["enabledMarker"]=page.locator("html").get_attribute("data-cjkcf-enabled")
            result["serviceWorkers"]=[w.url for w in ctx.service_workers]
            return result
        worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
        result["worker"]=worker.url
        if worker.evaluate("()=>chrome.runtime.getManifest().name")!="CJK Context Font":
            raise RuntimeError("unexpected worker")
        def setting(values,condition):
            worker.evaluate("v=>chrome.storage.sync.set(v)",values)
            page.wait_for_function(condition,timeout=10000)
            page.wait_for_timeout(350)
        result["phases"]={}
        ph=result["phases"]
        setting({"enabled":False},"document.documentElement.dataset.cjkcfEnabled==='false' && !document.querySelector('[data-cjkcf-applied]')")
        ph["off"]=capture(page,out,name+"-off")
        setting({"enabled":True},"document.querySelector('#ja')?.dataset.cjkcfApplied==='1' && document.querySelector('#zh-serif')?.dataset.cjkcfApplied==='1'")
        ph["on"]=capture(page,out,name+"-on")
        a,b=ph["off"]["rows"],ph["on"]["rows"]
        checks=result["checks"]={}
        for id,(lang,css,allowed) in EXPECTED.items():
            row=b[id]; checks[id+"-language"]=row["language"]==lang
            checks[id+"-css"]=first(row["font"])==css
            checks[id+"-actual"]=bool(actual(row)) and actual(row)<=allowed
        checks["textAndChildren"]=all(a[k]["text"]==b[k]["text"] and a[k]["children"]==b[k]["children"] for k in IDS)
        checks["rubyInputProtected"]=all(not b[k]["marked"] and b[k]["font"]==a[k]["font"] and b[k]["value"]==a[k]["value"] for k in ("ruby","input"))
        checks["noWrappers"]=ph["on"]["wrappers"]==0
        checks["noNewHorizontalOverflow"]=all(not (b[k]["rangeOutsideHorizontal"] and not a[k]["rangeOutsideHorizontal"]) for k in EXPECTED)
        page.locator("#action").click();checks["buttonStillWorks"]=page.evaluate("window.clicks")==1
        setting({"jaSans":f'"{MISSING}","Microsoft YaHei UI",sans-serif'},f"getComputedStyle(document.querySelector('#ja')).fontFamily.includes('{MISSING}')")
        ph["fallback"]=capture(page,out,name+"-fallback")
        checks["explicitFallback"]=first(ph["fallback"]["rows"]["ja"]["font"])==MISSING and actual(ph["fallback"]["rows"]["ja"])=={"Microsoft YaHei UI"}
        setting({"enabled":False},"document.documentElement.dataset.cjkcfEnabled==='false' && !document.querySelector('[data-cjkcf-applied]')")
        ph["restored"]=capture(page,out,name+"-restored")
        c=ph["restored"]["rows"]
        checks["restoreCSSAndActual"]=all(a[k]["font"]==c[k]["font"] and actual(a[k])==actual(c[k]) and not c[k]["marked"] for k in EXPECTED)
        checks["restoredStructure"]=all(a[k]["children"]==c[k]["children"] and a[k]["value"]==c[k]["value"] for k in IDS)
        result["status"]="PASS" if all(checks.values()) else "FAIL"
    except Exception as e:result["error"]=repr(e);result["status"]="FAIL" if result.get("worker") else "BLOCKED"
    finally:
        if ctx:
            try:ctx.close()
            except Exception:pass
        shutil.rmtree(profile,ignore_errors=True)
    return result
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--only",nargs="+",choices=["chromium","chrome","edge"],default=["chromium","chrome","edge"]);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    head=subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()
    result={"head":head,"fixtureSha256":hashlib.sha256((FIXTURES/"r4_layout_matrix.html").read_bytes()).hexdigest(),"browsers":[]}
    paths={"chromium":os.environ.get("CHROMIUM_PATH"),"chrome":r"C:\Program Files\Google\Chrome\Application\chrome.exe","edge":r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"}
    with sync_playwright() as pw,serve_directory(FIXTURES) as base:
        for name in args.only:
            r=run(pw,name,paths[name],base+"/r4_layout_matrix.html?cjkcf_test=1",args.output)
            result["browsers"].append(r);write_json(args.output/"matrix.json",result)
            print(json.dumps({"browser":name,"status":r["status"],"version":r.get("version",{}).get("product"),"checks":len(r.get("checks",{})),"failed":[k for k,v in r.get("checks",{}).items() if not v],"reason":r.get("reason"),"error":r.get("error")},ensure_ascii=True),flush=True)
    return 1 if any(r["status"]=="FAIL" for r in result["browsers"]) else (2 if any(r["status"]!="PASS" for r in result["browsers"]) else 0)
if __name__=="__main__":raise SystemExit(main())
