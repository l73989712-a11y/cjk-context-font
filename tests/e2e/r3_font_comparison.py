"""Frozen same-machine A/B/C font comparison; baseline tree is read only."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES, EXTENSION, cdp_platform_fonts, local_diagnostics, serve_directory, write_json

ROOT=Path(__file__).resolve().parents[2]
R2=ROOT.parent/"cjk-context-font-r2"
SAMPLES=["#ja-wbr","#ja-plain","#decorative-zh","#complex-mixed","#protected-ruby"]
JA={"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo"}
ZH={"Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC"}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def metadata(root,extension):
    head=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    files={}
    for name in ("content.js","core.js","text-engine.js","site-adapters.js"):
        src=root/"src/content"/name
        built=extension/name
        files[name]={"source":sha(src),"built":sha(built),"match":src.read_bytes().replace(b"\r\n",b"\n")==built.read_bytes()}
    return {"head":head,"extension":str(extension),"files":files}

def family_set(row):
    return {f["familyName"] for f in row["cdp"].get("fonts",[]) if f.get("glyphCount",0)>0}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(); out=args.output; out.mkdir(parents=True,exist_ok=True)
    result={"status":"FAIL","fixtureSha256":sha(FIXTURES/"r3_font_comparison.html"),"cases":{}}
    try:
        result["baseline"]=metadata(R2,R2/"dist/chromium")
        result["candidate"]=metadata(ROOT,EXTENSION)
        if not result["baseline"]["head"].startswith("f689217") or not all(x["match"] for k in ("baseline","candidate") for x in result[k]["files"].values()):
            raise RuntimeError("baseline or candidate build not verified")
        with sync_playwright() as pw, serve_directory(FIXTURES) as base:
            for label,extension in (("off",None),("r2",R2/"dist/chromium"),("r3",EXTENSION)):
                profile=Path(tempfile.mkdtemp(prefix="cjkcf-r3-abc-"))
                ctx=None
                try:
                    kwargs={"user_data_dir":str(profile),"headless":False,"chromium_sandbox":True,"viewport":{"width":1280,"height":720},"device_scale_factor":1}
                    if extension: kwargs["args"]=[f"--disable-extensions-except={extension}",f"--load-extension={extension}"]
                    if os.environ.get("CHROMIUM_PATH"): kwargs["executable_path"]=os.environ["CHROMIUM_PATH"]
                    ctx=pw.chromium.launch_persistent_context(**kwargs)
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(base+"/r3_font_comparison.html?cjkcf_test=1",wait_until="domcontentloaded",timeout=15000)
                    if extension: page.wait_for_function("document.querySelector('#ja-plain')?.dataset.cjkcfApplied === '1'",timeout=15000)
                    page.wait_for_timeout(400)
                    rows={}
                    for selector in SAMPLES:
                        row=page.locator(selector).evaluate("""e=>({text:e.textContent,children:[...e.childNodes].map(n=>({type:n.nodeType,tag:n.localName||null,text:n.textContent})),applied:e.dataset.cjkcfApplied==='1',language:e.dataset.cjkcfLanguage||null,fontFamily:getComputedStyle(e).fontFamily,rect:{width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height}})""")
                        row["cdp"]=cdp_platform_fonts(page,selector)
                        row["screenshot"]=str(out/(label+"-"+selector[1:]+".png"))
                        page.locator(selector).screenshot(path=row["screenshot"],timeout=5000)
                        rows[selector]=row
                    result["cases"][label]={"rows":rows,"wrappers":page.locator('[data-cjkcf-wrapper="1"]').count(),"diagnostics":local_diagnostics(page) if extension else None,
                        "viewport":page.viewport_size,"dpr":page.evaluate("devicePixelRatio")}
                finally:
                    if ctx: ctx.close()
                    shutil.rmtree(profile,ignore_errors=True)
        a,b,c=(result["cases"][k]["rows"] for k in ("off","r2","r3"))
        checks={
          "sameTextAndChildren":all(a[s]["text"]==b[s]["text"]==c[s]["text"] and a[s]["children"]==b[s]["children"]==c[s]["children"] for s in SAMPLES),
          "baselineWbrUnmarked":not b["#ja-wbr"]["applied"],
          "candidateWbrJapanese":c["#ja-wbr"]["language"]=="ja",
          "candidateWbrActualJapanese":bool(family_set(c["#ja-wbr"])) and family_set(c["#ja-wbr"])<=JA,
          "baselineDecorativeMisclassified":b["#decorative-zh"]["language"]=="ja",
          "candidateDecorativeChinese":c["#decorative-zh"]["language"]=="zh-Hans" and c["#decorative-zh"]["fontFamily"].split(",",1)[0].strip().strip('"') in ZH,
          "candidateDecorativeActualChineseObserved":bool(family_set(c["#decorative-zh"])&ZH),
          "plainJapanesePreserved":b["#ja-plain"]["language"]==c["#ja-plain"]["language"]=="ja",
          "complexMixedStillProtected":not c["#complex-mixed"]["applied"],
          "rubyUnmarked":not c["#protected-ruby"]["applied"],
          "noWrappers":all(x["wrappers"]==0 for x in result["cases"].values()),
        }
        result["checks"]=checks
        result["status"]="PASS" if all(checks.values()) else "FAIL"
        result["visualReview"]="UNKNOWN"
    except Exception as exc: result["error"]=repr(exc)
    write_json(out/"comparison.json",result)
    print(json.dumps({"status":result["status"],"checks":result.get("checks"),"error":result.get("error"),"fonts":{k:{s:sorted(family_set(r)) for s,r in x["rows"].items()} for k,x in result["cases"].items()}},ensure_ascii=True),flush=True)
    return 0 if result["status"]=="PASS" else 1

if __name__=="__main__":
    raise SystemExit(main())
