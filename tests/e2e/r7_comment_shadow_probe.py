"""R7.3 opt-in/opt-out observation on a public Bilibili video.
Disposable profile; no sign-in or posting. No comment text is saved.
"""
import argparse,json,tempfile,time,collections,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION
from r2_quality_harness import R2_PUBLIC_CASES
from r3_site_evidence import diagnostics

SAMPLE=r"""elements=>{
 const cjk=/[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]/u;
 const rows=[],seen=new Set();let roots=0,visited=0,styles=0;
 function walk(root,path,depth){
  if(!root||seen.has(root)||depth>12||visited>=5000||rows.length>=80)return;
  seen.add(root);if(root instanceof ShadowRoot){roots++;styles+=root.querySelectorAll('style[data-cjkcf-shadow-style]').length}
  const w=document.createTreeWalker(root,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
  let i=0;
  for(let n=w.currentNode;n;n=w.nextNode()){
   if(++visited>5000||rows.length>=80)return;
   i++;if(n.nodeType===1&&n.shadowRoot)walk(n.shadowRoot,path+'/'+n.localName+':'+i,depth+1);
   if(n.nodeType!==3||!cjk.test(n.nodeValue||'')||!n.parentElement)continue;
   const p=n.parentElement;
   if(p.closest('script,style,[hidden],[aria-hidden="true"],ruby,rt,rp,code,pre,[contenteditable="true"]'))continue;
   const range=document.createRange();range.selectNodeContents(n);
   const style=getComputedStyle(p);
   if(style.visibility!=='visible'||!Array.from(range.getClientRects()).some(r=>r.width>0&&r.height>0))continue;
   const owner=p.closest('[data-cjkcf-applied="1"]');
   rows.push({path:path+'/'+p.localName+':'+i,tag:p.localName,shadow:p.getRootNode() instanceof ShadowRoot,text:n.nodeValue,marked:!!owner,language:owner?.dataset.cjkcfLanguage||null,font:style.fontFamily,bodyCandidate:!!p.closest('#content,.reply-content,#content-text')});
  }
 }
 elements.slice(0,12).forEach((e,i)=>walk(e,'component'+i,0));
 return {components:elements.length,roots,styles,visited,rows}
}"""
def phase(page,worker):
    samples=[]
    for _ in range(8):
        page.wait_for_timeout(500)
        d=diagnostics(worker).get("diagnostics",{})
        samples.append({k:d.get(k) for k in ("queueLength","pendingMutationRoots","pendingCharacterTimers","lastError")})
        if len(samples)>=2 and all(x.get("queueLength")==0 and not x.get("pendingMutationRoots") and not x.get("pendingCharacterTimers") for x in samples[-2:]):break
    a=page.locator("bili-comment-renderer").evaluate_all(SAMPLE)
    for row in a["rows"]:
        row["textHash"]=hashlib.sha256(row.pop("text").encode()).hexdigest()
    a["diag"]=samples[-1];a["settled"]=len(samples)>=2 and all(x.get("queueLength")==0 and not x.get("pendingMutationRoots") and not x.get("pendingCharacterTimers") for x in samples[-2:])
    return a
def compare(a,b,c):
    def index(s):
        # Only uniquely matched text/tag within shadow scope, independent of injected styles.
        groups=collections.defaultdict(list)
        for r in s["rows"]:
            if r["shadow"]:groups[(r["tag"],r["textHash"])].append(r)
        return {k:v[0] for k,v in groups.items() if len(v)==1}
    x,y,z=map(index,(a,b,c));common=x.keys()&y.keys()&z.keys()
    return {"matchedUnique":len(common),"gainedOn":sum(not x[k]["marked"] and y[k]["marked"] for k in common),"restoredOff":sum(not z[k]["marked"] and z[k]["font"]==x[k]["font"] for k in common),"bodyCandidates":sum(y[k]["bodyCandidate"] for k in common)}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--chromium",required=True);args=ap.parse_args()
    result={"status":"INCOMPLETE","phases":{}}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r73-") as tmp,sync_playwright() as pw:
            ctx=pw.chromium.launch_persistent_context(tmp,executable_path=args.chromium,headless=False,chromium_sandbox=True,viewport={"width":1280,"height":720},args=[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"])
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                response=page.goto(dict(R2_PUBLIC_CASES)["bilibili-video"],wait_until="domcontentloaded",timeout=25000)
                result["http"]=response.status if response else None
                worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                page.wait_for_timeout(2200)
                for ratio in (0.4,0.85):
                    page.evaluate("r=>{const s=document.scrollingElement;s.scrollTo(0,(s.scrollHeight-s.clientHeight)*r)}",ratio)
                    page.wait_for_timeout(900)
                for name,enabled in (("off",False),("on",True),("restored",False)):
                    worker.evaluate("v=>chrome.storage.sync.set({processOpenShadowRoots:v})",enabled)
                    a=phase(page,worker);result["phases"][name]=a
                    print(json.dumps({"phase":name,"components":a["components"],"roots":a["roots"],"styles":a["styles"],"rows":len(a["rows"]),"marked":sum(r["marked"] for r in a["rows"]),"shadowRows":sum(r["shadow"] for r in a["rows"]),"bodyCandidates":sum(r["bodyCandidate"] for r in a["rows"]),"settled":a["settled"]}),flush=True)
                result["comparison"]=compare(*(result["phases"][k] for k in ("off","on","restored")))
                result["status"]="OBSERVED" if result["comparison"]["matchedUnique"] else "BLOCKED"
            finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"status":result["status"],"comparison":result.get("comparison"),"error":result.get("error")}),flush=True)
    return 0 if result["status"]=="OBSERVED" else 2
if __name__=="__main__":raise SystemExit(main())
