"""R7 focused public search probe: structural tags and per-language actual fonts.

No account sign-in, no page interaction beyond navigation, no page text export.
"""
import argparse,json,tempfile,collections
from pathlib import Path
from playwright.sync_api import sync_playwright
from r3_site_evidence import SNAPSHOT,settle
from r2_quality_harness import R2_PUBLIC_CASES
from r1_harness import EXTENSION
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);args=ap.parse_args()
    results=[]
    with sync_playwright() as pw:
        for label,url in R2_PUBLIC_CASES:
            if label not in {"youtube-search","bilibili-search"}:continue
            r={"site":label,"status":"BLOCKED"}
            try:
                with tempfile.TemporaryDirectory(prefix="cjkcf-r7-focused-") as tmp:
                    ctx=pw.chromium.launch_persistent_context(tmp,executable_path=args.chromium,headless=False,chromium_sandbox=True,viewport={"width":1280,"height":720},args=[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"])
                    try:
                        page=ctx.pages[0] if ctx.pages else ctx.new_page()
                        response=page.goto(url,wait_until="domcontentloaded",timeout=20000)
                        r["http"]=response.status if response else None
                        page.wait_for_function("document.documentElement.dataset.cjkcfEnabled==='true'",timeout=8000)
                        page.wait_for_timeout(1800)
                        worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                        r["settled"]=settle(page,worker)["settled"]
                        snapshot=page.evaluate(SNAPSHOT)
                        r["counts"]=snapshot["counts"]
                        visible=[x for x in snapshot["rows"] if x["rendered"]]
                        r["languages"]=dict(collections.Counter(x["language"] for x in visible if x["direct"] or x["inherited"]))
                        picks=[];seen=set()
                        for lang in ("ja","zh-Hans","zh-Hant","ko"):
                            group=sorted([x for x in visible if x["language"]==lang and (x["direct"] or x["inherited"])],key=lambda x:not x["inViewport"])
                            n=0
                            for x in group:
                                if x["selector"] in seen:continue
                                picks.append(x);seen.add(x["selector"]);n+=1
                                if n==4:break
                        cdp=ctx.new_cdp_session(page);cdp.send("DOM.enable");cdp.send("CSS.enable")
                        doc=cdp.send("DOM.getDocument",{"depth":0})["root"]["nodeId"]
                        fonts=[]
                        for x in picks:
                            try:
                                node=cdp.send("DOM.querySelector",{"nodeId":doc,"selector":x["selector"]})["nodeId"]
                                ff=cdp.send("CSS.getPlatformFontsForNode",{"nodeId":node}).get("fonts",[]) if node else []
                                fonts.append({"language":x["language"],"tag":x["tag"],"fontFamily":x["fontFamily"],"fonts":ff})
                            except Exception as e:fonts.append({"language":x["language"],"error":repr(e)})
                        cdp.detach();r["fonts"]=fonts
                        selected=list(dict.fromkeys(x["selector"] for x in visible if not(x["direct"] or x["inherited"])))[:35]
                        r["complex"]=page.evaluate("""selectors=>selectors.map(s=>{const p=document.querySelector(s);if(!p)return null;return {tag:p.localName,children:[...p.children].map(e=>({tag:e.localName,classes:[...e.classList].slice(0,5),marked:e.dataset.cjkcfApplied==='1',language:e.dataset.cjkcfLanguage||null})),directTextNodes:[...p.childNodes].filter(n=>n.nodeType===3).length}}).filter(Boolean)""",selected)
                        r["status"]="OBSERVED" if r["settled"] and visible else "BLOCKED"
                    finally:ctx.close()
            except Exception as e:r["error"]=repr(e)
            results.append(r)
            print(json.dumps({"site":label,"status":r["status"],"counts":r.get("counts"),"languageSamples":dict(collections.Counter(x["language"] for x in r.get("fonts",[]))),"error":r.get("error")}),flush=True)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    return 0 if len(results)==2 and all(x["status"]=="OBSERVED" for x in results) else 2
if __name__=="__main__":raise SystemExit(main())
