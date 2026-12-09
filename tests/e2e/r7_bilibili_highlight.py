"""Site adapter contract using synthetic HTTP responses in a disposable browser.
All requests to the fixture host are locally fulfilled; no live site access.
"""
import argparse,json,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION
from r3_site_evidence import diagnostics
HTML="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>em.keyword{color:#e43;font-style:normal}h3{font-family:Arial,sans-serif}</style><main>
<h3 id="zh" class="bili-video-card__info--tit">这个视频<em class="keyword">真的</em>很好看</h3>
<h3 id="ja" class="bili-video-card__info--tit">日本語の<em class="keyword">かわいい</em>動画を見ます</h3>
<h3 id="mixed" class="bili-video-card__info--tit">日本語の動画<em class="keyword">这个视频真的很好看</em>を見ます</h3>
<h3 id="explicit" class="bili-video-card__info--tit">这个视频<em class="keyword" lang="ja">日本語の動画</em>很好看</h3>
<h3 id="rich" class="bili-video-card__info--tit">这个视频<strong>真的</strong>很好看</h3>
<h3 id="protected" class="bili-video-card__info--tit">这个视频<em class="keyword" data-cjkcf-ignore="true">真的</em>很好看</h3>
</main></html>"""
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);a=ap.parse_args()
    result={"status":"INCOMPLETE","checks":{},"phases":{}}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r72-") as tmp,sync_playwright() as pw:
            ctx=pw.chromium.launch_persistent_context(tmp,executable_path=a.chromium,headless=False,chromium_sandbox=True,args=[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"])
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                page.route("**/*",lambda route: route.fulfill(status=200,content_type="text/html; charset=utf-8",body=HTML) if route.request.is_navigation_request() else route.abort())
                page.goto("https://search.bilibili.com/cjkcf-synthetic-test",wait_until="domcontentloaded")
                worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                def settle():
                    page.wait_for_timeout(1200)
                    for _ in range(20):
                        d=diagnostics(worker).get("diagnostics",{})
                        if d.get("queueLength")==0 and not d.get("pendingMutationRoots") and not d.get("pendingCharacterTimers"):return d
                        page.wait_for_timeout(250)
                    return d
                def snap():
                    return page.evaluate("""()=>Object.fromEntries([...document.querySelectorAll('h3')].map(p=>[p.id,{text:p.textContent,tag:p.firstElementChild?.tagName,highlightClass:p.firstElementChild?.classList.contains('keyword'),highlightColor:p.firstElementChild?getComputedStyle(p.firstElementChild).color:null,marked:p.dataset.cjkcfApplied==='1',language:p.dataset.cjkcfLanguage||null,childLang:p.firstElementChild?.dataset.cjkcfLanguage||null,wrappers:p.querySelectorAll('[data-cjkcf-wrapper]').length}]))""")
                d=settle();s=snap();result["phases"]["initial"]=s;result["diagnostics"]=d
                result["checks"]["searchAdapter"]=d.get("adapterId")=="bilibili"
                result["checks"]["sameLanguageZh"]=s["zh"]["language"]=="zh-Hans"
                result["checks"]["sameLanguageJa"]=s["ja"]["language"]=="ja"
                result["checks"]["mixedAndExplicitRejected"]=not s["mixed"]["marked"] and not s["explicit"]["marked"]
                result["checks"]["richAndProtectedRejected"]=not s["rich"]["marked"] and not s["protected"]["marked"] and not s["protected"]["childLang"]
                result["checks"]["highlightPreserved"]=all(s[k]["tag"]=="EM" and s[k]["highlightClass"] and s[k]["highlightColor"]=="rgb(238, 68, 51)" for k in ("zh","ja"))
                page.evaluate("""()=>document.querySelector('#ja em').firstChild.data='这个视频真的很好看'""")
                settle();m=snap();result["phases"]["mutation"]=m
                result["checks"]["conflictRevokesParent"]=not m["ja"]["marked"] and m["ja"]["childLang"]=="zh-Hans"
                page.evaluate("""()=>document.querySelector('#ja em').firstChild.data='かわいい'""")
                settle();t=snap();result["phases"]["restored"]=t
                result["checks"]["sameLanguageRestored"]=t["ja"]["language"]=="ja"
                result["checks"]["noWrappers"]=all(not x["wrappers"] for x in t.values())
                result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
            finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")}),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
