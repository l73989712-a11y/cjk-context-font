"""R3 opt-in nested shadow lifecycle; real isolated extension, no default changes."""
from __future__ import annotations
import argparse,json,shutil,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES,serve_directory,local_diagnostics,write_json
from r2_quality_harness import launch_context

JA={"Noto Sans JP","Noto Sans CJK JP","Yu Gothic UI","Yu Gothic","Meiryo"}
ZH={"Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC"}
KO={"Noto Sans KR","Noto Sans CJK KR","Malgun Gothic"}
def snapshot(page,host):
    return page.evaluate("""host=>{
      const root=window.innerRoot(host);
      const rows={};
      for(const id of ['ja','zh','ko','english']){
        const e=root.querySelector('#'+id);
        rows[id]={text:e.textContent,language:e.dataset.cjkcfLanguage||null,marked:e.dataset.cjkcfApplied==='1',font:getComputedStyle(e).fontFamily};
      }
      return {rows, styles:root.querySelectorAll('style[data-cjkcf-shadow-style]').length,
        outerStyles:document.getElementById(host).shadowRoot.querySelectorAll('style[data-cjkcf-shadow-style]').length,
        wrappers:root.querySelectorAll('[data-cjkcf-wrapper]').length,
        rubyMarks:root.querySelectorAll('ruby[data-cjkcf-applied], ruby [data-cjkcf-applied]').length};
    }""",host)

def actual_fonts(page,host,id):
    client=page.context.new_cdp_session(page)
    try:
        client.send("DOM.enable");client.send("CSS.enable");client.send("DOM.getDocument",{"depth":1,"pierce":True})
        expression="window.innerRoot("+json.dumps(host)+").querySelector("+json.dumps("#"+id)+")"
        obj=client.send("Runtime.evaluate",{"expression":expression})["result"]["objectId"]
        node=client.send("DOM.requestNode",{"objectId":obj})["nodeId"]
        return client.send("CSS.getPlatformFontsForNode",{"nodeId":node})["fonts"]
    finally:client.detach()

def family_ok(fonts,allowed):
    actual={f.get("familyName") for f in fonts if f.get("glyphCount",0)>0}
    return bool(actual) and actual<=allowed

def settle(page,ms=1800):
    page.wait_for_timeout(ms)

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r3-shadow-"))
    result={"status":"FAIL","checks":{},"phases":{}}
    try:
        with sync_playwright() as pw,serve_directory(FIXTURES) as base:
            ctx=launch_context(pw,profile,extension=True)
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(base+"/r3_shadow_comments.html?cjkcf_test=1",wait_until="domcontentloaded")
                page.wait_for_function("document.querySelector('#light')?.dataset.cjkcfApplied==='1'",timeout=15000)
                worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                def setting(**values):
                    worker.evaluate("values=>chrome.storage.sync.set(values)",values);settle(page)
                def phase(name,host="initial"):
                    s=snapshot(page,host);result["phases"][name]=s;return s
                def no_marks(s):return not any(r["marked"] for r in s["rows"].values())
                def correct(s):return all(s["rows"][k]["language"]==v for k,v in {"ja":"ja","zh":"zh-Hans","ko":"ko"}.items())
                a=phase("defaultOff")
                result["checks"]["defaultNoShadowIntervention"]=no_marks(a) and a["styles"]==a["outerStyles"]==0
                result["fontsOff"]=actual_fonts(page,"initial","ja")
                setting(processOpenShadowRoots=True)
                b=phase("enabled")
                result["checks"]["nestedOptIn"]=correct(b) and b["styles"]==b["outerStyles"]==1
                result["fontsOn"]={k:actual_fonts(page,"initial",k) for k in ("ja","zh","ko")}
                result["checks"]["actualFonts"]=all(family_ok(result["fontsOn"][k],allowed) for k,allowed in (("ja",JA),("zh",ZH),("ko",KO)))
                result["checks"]["protectedHostSkipped"]=no_marks(phase("protectedHost","protected"))
                result["checks"]["rubyAndWrappersProtected"]=b["rubyMarks"]==b["wrappers"]==0
                page.evaluate("window.addComment('late')");settle(page)
                result["checks"]["lateHostDiscovered"]=correct(phase("late","late"))
                page.evaluate("window.innerRoot('initial').querySelector('#ja').firstChild.data='这个视频真的很好看'");settle(page)
                result["checks"]["dynamicLanguage"]=phase("changed")["rows"]["ja"]["language"]=="zh-Hans"
                setting(processOpenShadowRoots=False)
                c=phase("optOut")
                result["checks"]["optOutRestores"]=no_marks(c) and c["styles"]==c["outerStyles"]==0 and c["rows"]["zh"]["font"]==a["rows"]["zh"]["font"]
                page.evaluate("window.innerRoot('initial').querySelector('#ja').firstChild.data='日本語の動画'");settle(page)
                result["checks"]["optOutPreventsObserverProcessing"]=no_marks(phase("optOutMutation"))
                setting(processOpenShadowRoots=True)
                result["checks"]["optInAgain"]=correct(phase("reEnabled"))
                setting(enabled=False)
                result["checks"]["globalOffRestores"]=no_marks(phase("disabled")) and phase("disabled")["styles"]==0
                page.evaluate("window.innerRoot('initial').querySelector('#zh').firstChild.data='这个视频很好'");settle(page)
                result["checks"]["globalOffPreventsProcessing"]=no_marks(phase("disabledMutation"))
                setting(enabled=True)
                result["checks"]["globalOnAgain"]=correct(phase("globalOnAgain"))
                diag=local_diagnostics(page) or {};result["diagnostics"]=diag
                result["checks"]["queueDrained"]=diag.get("queueLength")==diag.get("pendingMutationRoots")==0 and not diag.get("lastError")
            finally:ctx.close()
    except Exception as exc:result["error"]=repr(exc)
    finally:shutil.rmtree(profile,ignore_errors=True)
    result["status"]="PASS" if result["checks"] and all(result["checks"].values()) and not result.get("error") else "FAIL"
    write_json(out/"shadow-lifecycle.json",result)
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")},ensure_ascii=True),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
