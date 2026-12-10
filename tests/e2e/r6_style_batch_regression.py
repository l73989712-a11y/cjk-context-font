"""Check leaf-style batching against mixed fonts and changing text."""
import argparse,json,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r6_large_page_benchmark import EXT,server
N=320

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);a=ap.parse_args()
    result={"status":"FAIL","checks":{}}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r64-style-") as tmp:
            root=Path(tmp);f=root/"fixtures";f.mkdir()
            html=['<!doctype html><meta charset="utf-8"><style>.original-serif{font-family:Georgia,serif}.original-sans{font-family:Arial,sans-serif}</style><main>']
            for i in range(N):
                family="serif" if i%4<2 else "sans";lang="ja" if i%2==0 else "zh-Hans";text="日本語の動画を見ます" if lang=="ja" else "这个视频真的很好看"
                html.append(f'<article class="original-{family}"><p data-expected-family="{family}" data-expected-lang="{lang}">{text}</p></article>')
            html.append('</main><div id="complex" class="original-serif">日本語の<wbr>動画を見ます</div><pre id="protected">日本語の動画を見ます</pre><p id="authored" lang="ja">日本語の動画を見ます</p>')
            (f/"index.html").write_text("".join(html),encoding="utf-8")
            with server(f) as base,sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(root/"profile"),executable_path=a.chromium,headless=False,chromium_sandbox=True,args=["--no-first-run","--no-default-browser-check","--no-proxy-server",f"--disable-extensions-except={EXT}",f"--load-extension={EXT}"])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(base+"/index.html?cjkcf_test=1",wait_until="domcontentloaded")
                    def stable():
                        page.wait_for_function("""n=>{const d=JSON.parse(document.documentElement.dataset.cjkcfR1Diagnostics||'{}');return d.queueLength===0&&!d.pendingCharacterTimers&&document.querySelectorAll('main p[data-cjkcf-applied="1"]').length===n}""",arg=N,polling=250,timeout=30000)
                    def correct():
                        return page.evaluate("""()=>[...document.querySelectorAll('main p')].every(p=>p.dataset.cjkcfLanguage===p.dataset.expectedLang&&p.classList.contains('cjkcf-'+p.dataset.expectedFamily))""")
                    stable();result["checks"]["mixedInheritedFamilies"]=correct()
                    result["checks"]["complexAndProtected"]=page.evaluate("""()=>document.querySelector('#complex').classList.contains('cjkcf-serif')&&!document.querySelector('#protected').dataset.cjkcfApplied""")
                    page.evaluate("""()=>{for(const p of document.querySelectorAll('main p')){p.dataset.expectedLang=p.dataset.expectedLang==='ja'?'zh-Hans':'ja';p.firstChild.data=p.dataset.expectedLang==='ja'?'日本語の動画を見ます':'这个视频真的很好看'}}""")
                    page.wait_for_function("""()=>[...document.querySelectorAll('main p')].every(p=>p.dataset.cjkcfLanguage===p.dataset.expectedLang)""",polling=250,timeout=30000)
                    stable();result["checks"]["dynamicLanguagePreservesFamily"]=correct()
                    worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
                    worker.evaluate("()=>chrome.storage.sync.set({enabled:false})")
                    page.wait_for_function("""()=>document.documentElement.dataset.cjkcfEnabled==='false'&&!document.querySelector('[data-cjkcf-applied]')""",polling=250,timeout=30000)
                    result["checks"]["originalFamilyRestored"]=page.evaluate("""()=>[...document.querySelectorAll('main p')].every(p=>getComputedStyle(p).fontFamily.toLowerCase().includes(p.dataset.expectedFamily==='serif'?'georgia':'arial'))""")
                    worker.evaluate("()=>chrome.storage.sync.set({enabled:true})")
                    stable();result["checks"]["reenable"]=correct()
                    worker.evaluate("()=>chrome.storage.sync.set({applyLangAttribute:true})")
                    page.wait_for_function("""()=>document.querySelector('main p')?.dataset.cjkcfAddedLang==='1'""",timeout=30000)
                    p=page.locator('main p').first
                    p.evaluate("e=>{e.firstChild.data='日本語の動画を見ます'}")
                    page.wait_for_function("""()=>document.querySelector('main p')?.getAttribute('lang')==='ja'""",timeout=30000)
                    result["checks"]["generatedLangTracksLanguage"]=p.get_attribute('data-cjkcf-language')=='ja'
                    worker.evaluate("()=>chrome.storage.sync.set({enabled:false})")
                    page.wait_for_function("""()=>document.documentElement.dataset.cjkcfEnabled==='false'&&!document.querySelector('[data-cjkcf-applied]')""",timeout=30000)
                    result["checks"]["langOwnershipRestored"]=p.get_attribute('lang') is None and page.locator('#authored').get_attribute('lang')=='ja'
                    result["checks"]["noWrappers"]=page.locator('[data-cjkcf-wrapper]').count()==0
                finally:ctx.close()
        result["status"]="PASS" if all(result["checks"].values()) and len(result["checks"])==8 else "FAIL"
    except Exception as e:result["error"]=repr(e)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(result),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
