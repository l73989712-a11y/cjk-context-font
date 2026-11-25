"""One bounded public Bilibili opt-in/off comparison in a disposable profile.
The same selector chain + exact text is required for paired observations.
No login or public-page diagnostics endpoint is added.
"""
from __future__ import annotations
import argparse,json,shutil,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import write_json
from r2_quality_harness import launch_context
from r3_site_evidence import settle,comment_probe

URL="https://www.bilibili.com/video/BV1GJ411x7h7"
SNAPSHOT=r"""elements=>{
 const rows=[],seen=new Set();let visited=0;
 const re=/[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]/u;
 function path(el){
   const parts=[];
   for(let e=el;e;e=e.parentElement){
     let n=1;for(let x=e.previousElementSibling;x;x=x.previousElementSibling)if(x.localName===e.localName)n++;
     parts.unshift(CSS.escape(e.localName)+':nth-of-type('+n+')');
   }
   const root=el.getRootNode();
   return (root instanceof ShadowRoot?path(root.host):[]).concat(parts.join('>'));
 }
 function visit(root,depth){
   if(!root||seen.has(root)||depth>12||visited>4000||rows.length>=40)return;
   seen.add(root);
   const walker=document.createTreeWalker(root,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
   for(let n=walker.currentNode;n;n=walker.nextNode()){
     if(++visited>4000||rows.length>=40)return;
     if(n.nodeType===1&&n.shadowRoot)visit(n.shadowRoot,depth+1);
     if(n.nodeType!==3||!re.test(n.nodeValue||'')||!n.parentElement)continue;
     const e=n.parentElement;if(!(e.getRootNode() instanceof ShadowRoot))continue;
     const r=document.createRange();r.selectNodeContents(n);
     if(getComputedStyle(e).visibility!=='visible'||!Array.from(r.getClientRects()).some(x=>x.width>0&&x.height>0))continue;
     if(e.closest('style,script,ruby,rt,rp,[hidden],[aria-hidden=true]'))continue;
     rows.push({chain:path(e),nodeIndex:Array.from(e.childNodes).indexOf(n),text:(n.nodeValue||'').trim().slice(0,240),
       truncated:(n.nodeValue||'').trim().length>240,language:e.dataset.cjkcfLanguage||null,
       marked:e.dataset.cjkcfApplied==='1',family:getComputedStyle(e).fontFamily});
   }
 }
 for(const e of elements.slice(0,4))visit(e,0);
 return {components:elements.length,visited,rows,scope:'up to 4 public comment components, rendered CJK including labels and usernames'};
}"""
def sample(page):
    data=page.locator("bili-comment-renderer").evaluate_all(SNAPSHOT)
    client=page.context.new_cdp_session(page)
    try:
        client.send("DOM.enable");client.send("CSS.enable");client.send("DOM.getDocument",{"depth":1,"pierce":True})
        for row in data["rows"][:12]:
            expr="(()=>{let r=document,e;for(const s of "+json.dumps(row["chain"])+"){e=r.querySelector(s);if(!e)return null;r=e.shadowRoot;}return e;})()"
            try:
                obj=client.send("Runtime.evaluate",{"expression":expr})["result"].get("objectId")
                if not obj:raise RuntimeError("element disappeared")
                node=client.send("DOM.requestNode",{"objectId":obj})["nodeId"]
                row["fonts"]=client.send("CSS.getPlatformFontsForNode",{"nodeId":node})["fonts"]
                client.send("Runtime.releaseObject",{"objectId":obj})
            except Exception as exc:row.update(fonts=[],fontError=repr(exc))
    finally:client.detach()
    return data
def match(a,b):
    def index(x):return {(tuple(r["chain"]),r["nodeIndex"],r["text"]):r for r in x["rows"] if not r["truncated"]}
    aa,bb=index(a),index(b)
    pairs=[]
    for k in aa.keys()&bb.keys():pairs.append({"off":aa[k],"on":bb[k]})
    return pairs
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r3-bili-optin-"))
    result={"status":"BLOCKED","url":URL,"profileIsolated":True}
    try:
        with sync_playwright() as pw:
            ctx=launch_context(pw,profile,extension=True)
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                response=page.goto(URL,wait_until="domcontentloaded",timeout=20000)
                result["httpStatus"]=response.status if response else None
                page.wait_for_function("document.documentElement.dataset.cjkcfEnabled==='true'",timeout=10000)
                worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                result["initialSettings"]=worker.evaluate("()=>chrome.storage.sync.get({processOpenShadowRoots:false})")
                result["comments"]=comment_probe(page,"bilibili-video")
                # Wait once for the lazy business component, with a hard bound.
                if not page.locator("bili-comment-renderer").count():
                    page.evaluate("()=>{const s=document.scrollingElement;if(s)s.scrollTo(0,s.scrollHeight)}")
                    try:
                        page.locator("bili-comment-renderer").first.wait_for(state="attached",timeout=8000)
                        result["commentReadiness"]="ATTACHED"
                    except Exception:
                        result["commentReadiness"]="BLOCKED"
                else:
                    result["commentReadiness"]="ATTACHED"
                result["offSettle"]=settle(page,worker)
                result["off"]=sample(page)
                if result["off"]["rows"]:
                    worker.evaluate("()=>chrome.storage.sync.set({processOpenShadowRoots:true})")
                    result["onSettle"]=settle(page,worker)
                    result["on"]=sample(page)
                    result["pairs"]=match(result["off"],result["on"])
                    worker.evaluate("()=>chrome.storage.sync.set({processOpenShadowRoots:false})")
                    result["restoreSettle"]=settle(page,worker)
                    result["restored"]=sample(page)
                    result["restorePairs"]=match(result["off"],result["restored"])
                    result["status"]="OBSERVED" if result["pairs"] else "PARTIAL"
            finally:ctx.close()
    except Exception as exc:result["error"]=repr(exc)
    finally:shutil.rmtree(profile,ignore_errors=True)
    write_json(args.output/"bili-shadow-optin.json",result)
    pairs=result.get("pairs",[])
    print(json.dumps({"status":result["status"],"off":len(result.get("off",{}).get("rows",[])),"on":len(result.get("on",{}).get("rows",[])),
      "matched":len(pairs),"gained":sum(not x["off"]["marked"] and x["on"]["marked"] for x in pairs),
      "restoredMatched":len(result.get("restorePairs",[])),"error":result.get("error")},ensure_ascii=True),flush=True)
    return 0 if result["status"]=="OBSERVED" else 2
if __name__=="__main__":raise SystemExit(main())
