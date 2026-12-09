"""Verify opt-in open Shadow Root discovery beyond the old 2500 element cap."""
import argparse,json,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION
from r6_large_page_benchmark import server
from r3_site_evidence import diagnostics
HTML="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><main id="main"></main>
<script>
const main=document.querySelector('#main');
function host(id,parent=main){const h=document.createElement('div');h.id=id;parent.append(h);const root=h.attachShadow({mode:'open'});const p=document.createElement('p');p.textContent='日本語の動画を見ます';root.append(p);return root}
host('early');for(let i=0;i<3200;i++)main.append(document.createElement('div'));
const late=host('late');host('nested',late);const ignored=host('protected');document.querySelector('#protected').dataset.cjkcfIgnore='true';
window.addLate=()=>host('dynamic');
</script></html>"""
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);a=ap.parse_args()
    result={"status":"FAIL","checks":{},"phases":{}}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r73-shadow-limit-") as tmp:
            f=Path(tmp)/"fixtures";f.mkdir();(f/"index.html").write_text(HTML,encoding="utf-8")
            with server(f) as base,sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(Path(tmp)/"profile"),executable_path=a.chromium,headless=False,chromium_sandbox=True,args=[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page();page.goto(base+"/index.html?cjkcf_test=1",wait_until="domcontentloaded")
                    worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                    def phase(name):
                        page.wait_for_timeout(1200)
                        for _ in range(60):
                            d=diagnostics(worker).get("diagnostics",{})
                            if d.get("queueLength")==0 and not d.get("pendingMutationRoots") and not d.get("pendingCharacterTimers"):break
                            page.wait_for_timeout(250)
                        v=page.evaluate("""()=>{const out={};for(const id of ['early','late','nested','protected','dynamic']){const h=id==='nested'?document.querySelector('#late').shadowRoot.querySelector('#nested'):document.querySelector('#'+id);if(!h)continue;const root=h.shadowRoot,p=root.querySelector('p');out[id]={language:p.dataset.cjkcfLanguage||null,marked:p.dataset.cjkcfApplied==='1',styles:root.querySelectorAll('style[data-cjkcf-shadow-style]').length,wrappers:root.querySelectorAll('[data-cjkcf-wrapper]').length}}return out}""")
                        result["phases"][name]=v;result["lastDiag"]=d;return v
                    off=phase("defaultOff");result["checks"]["defaultOff"]=all(not x["marked"] and x["styles"]==0 for x in off.values())
                    worker.evaluate("()=>chrome.storage.sync.set({processOpenShadowRoots:true})")
                    on=phase("on")
                    for k in ("early","late","nested"):result["checks"][k+"Discovered"]=on[k]["language"]=="ja" and on[k]["styles"]==1
                    result["checks"]["protectedSkipped"]=not on["protected"]["marked"] and on["protected"]["styles"]==0
                    page.evaluate("window.addLate()");dyn=phase("dynamic")
                    result["checks"]["dynamicDiscovered"]=dyn["dynamic"]["language"]=="ja"
                    worker.evaluate("()=>chrome.storage.sync.set({processOpenShadowRoots:false})")
                    restore=phase("restored");result["checks"]["restored"]=all(not x["marked"] and x["styles"]==0 for x in restore.values())
                    result["checks"]["noWrappersOrErrors"]=all(not x["wrappers"] for v in result["phases"].values() for x in v.values()) and not result["lastDiag"].get("lastError")
                    result["status"]="PASS" if all(result["checks"].values()) else "FAIL"
                finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"checks":result["checks"],"error":result.get("error")}),flush=True)
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
