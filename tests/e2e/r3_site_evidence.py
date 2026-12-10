"""R3 bounded real-site probe: independent text inventory and extension diagnostics.

No new production diagnostic endpoints. Uses only the existing extension message
interface in a disposable browser context. Marker and actual font evidence
are separate. A CDP sample describes the element, not each character.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION, write_json
from r2_quality_harness import R2_PUBLIC_CASES

SNAPSHOT = r"""() => {
  const pattern = /[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3040-\u30ff\u31f0-\u31ff\uff66-\uff9d\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]/u;
  const protectedSelector = 'ruby,rt,rp,[data-kt-generated="true"],[data-cjkcf-ignore="true"],[data-cjkcf-wrapper="1"],[data-cjkcf-generated="1"],[hidden],[aria-hidden="true"],[contenteditable="true"],[contenteditable="plaintext-only"],script,style,noscript,textarea,input,select,option,code,pre,kbd,samp,svg,math,canvas,iframe,object,embed,template,.CodeMirror,.monaco-editor,.ace_editor';
  const path = element => {
    const parts = [];
    for (let e = element; e; e = e.parentElement) {
      const tag = CSS.escape(e.localName);
      let nth = 1;
      for (let prev = e.previousElementSibling; prev; prev = prev.previousElementSibling)
        if (prev.localName === e.localName) nth++;
      parts.unshift(tag + ':nth-of-type(' + nth + ')');
    }
    return parts.join('>');
  };
  const rows = []; let truncated = false;
  const walker = document.createTreeWalker(document.body || document, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, parent = node.parentElement, text = node.nodeValue || '';
    if (!parent || !pattern.test(text)) continue;
    if (rows.length >= 1800) {truncated = true; break;}
    const style = getComputedStyle(parent), range = document.createRange();
    range.selectNodeContents(node);
    const rects = Array.from(range.getClientRects()).filter(r => r.width > 0 && r.height > 0);
    const exclusion = parent.closest(protectedSelector);
    const rendered = !exclusion && style.visibility === 'visible' && rects.length > 0;
    const direct = parent.dataset.cjkcfApplied === '1';
    const owner = parent.closest('[data-cjkcf-applied="1"]');
    rows.push({
      selector:path(parent), nodeIndex:Array.from(parent.childNodes).indexOf(node),
      text:text.slice(0,240), textTruncated:text.length>240,
      cjkCount:Array.from(text).filter(c=>pattern.test(c)).length,
      rendered, inViewport:rendered&&rects.some(r=>r.bottom>0&&r.right>0&&r.top<innerHeight&&r.left<innerWidth),
      exclusion:exclusion?exclusion.localName:null,
      direct, inherited:!direct&&Boolean(owner), language:owner?.dataset.cjkcfLanguage||null,
      reason:owner?.dataset.cjkcfReason||null, fontFamily:style.fontFamily,
      ownerFontFamily:owner?getComputedStyle(owner).fontFamily:null,
      childCount:parent.childNodes.length, tag:parent.localName
    });
  }
  const visible=rows.filter(r=>r.rendered);
  const scroll=document.scrollingElement;
  return {url:location.href,title:document.title,lang:document.documentElement.lang,
    enabled:document.documentElement.dataset.cjkcfEnabled||null,
    appliedElements:document.querySelectorAll('[data-cjkcf-applied="1"]').length,
    wrappers:document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,
    bodyTextLength:(document.body?.innerText||'').length,
    viewport:{width:innerWidth,height:innerHeight,dpr:devicePixelRatio},
    scroll:{top:scroll?.scrollTop??null,height:scroll?.scrollHeight??null,clientHeight:scroll?.clientHeight??null},
    scope:'main-document light DOM; first 1800 candidate text nodes; rendered range not viewport-only',
    truncated,counts:{candidates:rows.length,rendered:visible.length,excluded:rows.filter(r=>r.exclusion).length,
      direct:visible.filter(r=>r.direct).length,inherited:visible.filter(r=>r.inherited).length,
      unmarked:visible.filter(r=>!r.direct&&!r.inherited).length},rows};
}"""

def diagnostics(worker, kind="CJKCF_GET_DIAGNOSTICS"):
    if worker is None:
        return {"status": "UNKNOWN", "error": "extension service worker unavailable"}
    try:
        return worker.evaluate("""async kind => {
          const tabs = await chrome.tabs.query({});
          if (tabs.length !== 1) return {status:'UNKNOWN',error:'isolated context is not single-tab'};
          return await Promise.race([
            chrome.tabs.sendMessage(tabs[0].id,{type:kind},{frameId:0}).catch(e=>({status:'UNKNOWN',error:String(e)})),
            new Promise(resolve=>setTimeout(()=>resolve({status:'UNKNOWN',error:'message timeout'}),3500))
          ]);
        }""", kind)
    except Exception as exc:
        return {"status":"UNKNOWN","error":repr(exc)}

def settle(page, worker, budget_seconds=8):
    """Bounded wait for rendered content and two consecutive empty-queue observations."""
    deadline=time.monotonic()+budget_seconds
    samples=[]
    consecutive=0
    last={}
    while time.monotonic()<deadline:
        last=diagnostics(worker)
        diag=last.get("diagnostics",{})
        body_len=page.evaluate("()=>(document.body?.innerText||'').trim().length")
        ready=body_len>=20 and diag.get("queueLength")==0 and diag.get("pendingMutationRoots")==0
        samples.append({"bodyTextLength":body_len,"queueLength":diag.get("queueLength"),
                        "pendingMutationRoots":diag.get("pendingMutationRoots"),"scanRuns":diag.get("counters",{}).get("scanRuns")})
        consecutive=consecutive+1 if ready else 0
        if consecutive>=2:
            return {"settled":True,"samples":samples,"diagnostics":last}
        if not last.get("ok"):
            break
        page.wait_for_timeout(500)
    return {"settled":False,"samples":samples,"diagnostics":last}

def fonts_for_inventory(page, snapshot, limit=12):
    candidates = [r for r in snapshot["rows"] if r["rendered"]]
    # Stratify by marked/unmarked, prefer current viewport; deduplicate element.
    chosen = []
    seen = set()
    for marked in (False, True):
        group = [r for r in candidates if (r["direct"] or r["inherited"]) == marked]
        group.sort(key=lambda r: not r["inViewport"])
        count = 0
        for row in group:
            if row["selector"] in seen:
                continue
            seen.add(row["selector"]); chosen.append(row); count += 1
            if count >= limit//2:
                break
    out=[]
    client=page.context.new_cdp_session(page)
    try:
        client.send("DOM.enable"); client.send("CSS.enable")
        root=client.send("DOM.getDocument",{"depth":0})["root"]["nodeId"]
        for row in chosen:
            record={k:row[k] for k in ("selector","text","language","direct","inherited","fontFamily")}
            try:
                node=client.send("DOM.querySelector",{"nodeId":root,"selector":row["selector"]})["nodeId"]
                record.update(client.send("CSS.getPlatformFontsForNode",{"nodeId":node}) if node else {"fonts":[]})
                record["status"]="OBSERVED" if any(f.get("glyphCount",0)>0 for f in record.get("fonts",[])) else "UNKNOWN"
            except Exception as exc:
                record.update(status="UNKNOWN",error=repr(exc),fonts=[])
            out.append(record)
    finally:
        client.detach()
    return out

def compare(before, after):
    def index(s):
        return {(r["selector"],r["nodeIndex"],r["text"]):r for r in s["rows"] if r["rendered"] and not r["textTruncated"]}
    a,b=index(before),index(after)
    common=a.keys()&b.keys()
    return {"matched":len(common),"beforeOnly":len(a.keys()-b.keys()),"afterOnly":len(b.keys()-a.keys()),
      "gainedMarker":sum(not(a[k]["direct"] or a[k]["inherited"]) and (b[k]["direct"] or b[k]["inherited"]) for k in common),
      "lostMarker":sum((a[k]["direct"] or a[k]["inherited"]) and not(b[k]["direct"] or b[k]["inherited"]) for k in common)}

def comment_probe(page, label):
    selectors = {
        "youtube-watch": ["#comments","ytd-comment-thread-renderer","#content-text"],
        "bilibili-video": [".reply-list",".reply-item",".bili-comment","bili-comments","bili-comment-thread-renderer","bili-comment-renderer","#content",".reply-content"],
    }.get(label, [])
    def state():
        return page.evaluate("""selectors => {
          const sc=document.scrollingElement;
          return {top:sc?.scrollTop??null,height:sc?.scrollHeight??null,clientHeight:sc?.clientHeight??null,
            selectors:Object.fromEntries(selectors.map(s=>[s,{count:document.querySelectorAll(s).length}])),
            openShadowHosts:Array.from(document.querySelectorAll('*')).filter(e=>e.shadowRoot).length};
        }""", selectors)
    out=[state()]
    for ratio in (0.4,0.85):
        page.evaluate("""ratio=>{const sc=document.scrollingElement;if(sc)sc.scrollTo(0,Math.max(0,sc.scrollHeight-sc.clientHeight)*ratio)}""",ratio)
        page.wait_for_timeout(700)
        out.append(state())
    observations={}
    for selector in selectors:
        loc=page.locator(selector)  # Playwright CSS pierces open shadow roots.
        try:
            count=loc.count()
            texts=[]
            for i in range(min(count,5)):
                el=loc.nth(i)
                if el.is_visible():
                    value=el.inner_text(timeout=1000).strip()
                    if value: texts.append(value[:160])
            observations[selector]={"countIncludingOpenShadow":count,"visibleNonemptySampleCount":len(texts),"textSamples":texts}
        except Exception as exc:
            observations[selector]={"status":"UNKNOWN","error":repr(exc)}
    return {"scrollTrace":out,"documentScrollMoved":any(x["top"]!=out[0]["top"] for x in out[1:]),"selectors":observations,
       "scope":"document scroller; inner site-specific scroll containers not guaranteed"}

def comment_component_text(page,label):
    """Inventory actual text ranges within public comment components, including open shadow roots."""
    selector="#content-text" if label=="youtube-watch" else "bili-comment-renderer"
    try:
        return page.locator(selector).evaluate_all(r"""elements=>{
          const cjk=/[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]/u;
          const rows=[]; let visited=0, shadowRoots=0, truncated=false;
          const seen=new Set();
          function visit(root,depth){
            if(!root||seen.has(root)||depth>10||truncated)return;
            seen.add(root);
            const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT);
            for(let node=walker.currentNode;node;node=walker.nextNode()){
              if(++visited>2500||rows.length>=50){truncated=true;return;}
              if(node.nodeType===1&&node.shadowRoot){shadowRoots++;visit(node.shadowRoot,depth+1);}
              if(node.nodeType!==3||!cjk.test(node.nodeValue||'')||!node.parentElement)continue;
              const parent=node.parentElement;
              if(parent.closest('script,style,[hidden],[aria-hidden="true"]'))continue;
              const range=document.createRange();range.selectNodeContents(node);
              const style=getComputedStyle(parent);
              if(style.visibility!=='visible'||!Array.from(range.getClientRects()).some(r=>r.width>0&&r.height>0))continue;
              rows.push({text:node.nodeValue.trim().slice(0,160),tag:parent.localName,
                shadow:parent.getRootNode() instanceof ShadowRoot,
                direct:parent.dataset.cjkcfApplied==='1',
                language:parent.dataset.cjkcfLanguage||null,fontFamily:style.fontFamily});
            }
          }
          for(const el of elements.slice(0,12))visit(el,0);
          return {componentCount:elements.length,sampledComponents:Math.min(elements.length,12),shadowRoots,visited,truncated,rows,
                  scope:'rendered CJK text within component; Bilibili includes labels/names, not confirmed comment body'};
        }""")
    except Exception as exc:
        return {"status":"UNKNOWN","error":repr(exc)}

def run_case(pw,label,url,output):
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r3-site-"))
    result={"label":label,"url":url,"status":"BLOCKED","profileIsolated":True,"sandboxRequested":True}
    ctx=None
    try:
        kwargs={"user_data_dir":str(profile),"headless":False,"chromium_sandbox":True,"viewport":{"width":1280,"height":720},
                "args":[f"--disable-extensions-except={EXTENSION}",f"--load-extension={EXTENSION}"]}
        if os.environ.get("CHROMIUM_PATH"):
            kwargs["executable_path"]=os.environ["CHROMIUM_PATH"]
        ctx=pw.chromium.launch_persistent_context(**kwargs)
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        response=page.goto(url,wait_until="domcontentloaded",timeout=20000)
        result["httpStatus"]=response.status if response else None
        try:
            page.wait_for_function("() => document.documentElement.dataset.cjkcfEnabled === 'true'",timeout=6000)
        except Exception:
            pass
        page.wait_for_timeout(1800)
        worker=ctx.service_workers[0] if ctx.service_workers else None
        if worker is None:
            try: worker=ctx.wait_for_event("serviceworker",timeout=3000)
            except Exception: pass
        result["workerPresent"]=worker is not None
        result["settleBefore"]=settle(page,worker)
        before=page.evaluate(SNAPSHOT)
        result["before"]=before
        result["diagnosticsBefore"]=result["settleBefore"]["diagnostics"]
        result["fontsBefore"]=fonts_for_inventory(page,before)
        if label=="niconico-search":
            result["rescanResponse"]=diagnostics(worker,"CJKCF_RESCAN")
            result["settleAfter"]=settle(page,worker)
            after=page.evaluate(SNAPSHOT)
            result["after"]=after
            result["diagnosticsAfter"]=result["settleAfter"]["diagnostics"]
            result["fontsAfter"]=fonts_for_inventory(page,after)
            result["matchedComparison"]=compare(before,after)
        if label in {"youtube-watch","bilibili-video"}:
            result["comments"]=comment_probe(page,label)
            result["settleAfterScroll"]=settle(page,worker)
            result["afterScroll"]=page.evaluate(SNAPSHOT)
            result["commentComponentText"]=comment_component_text(page,label)
            result["fontsAfterScroll"]=fonts_for_inventory(page,result["afterScroll"])
        try:
            page.screenshot(path=str(output/f"{label}.png"),timeout=5000)
            result["screenshotCapture"]="PASS"
        except Exception as exc:
            result.update(screenshotCapture="BLOCKED",screenshotError=repr(exc))
        result["status"]="OBSERVED" if before["counts"]["rendered"] else "BLOCKED"
    except Exception as exc:
        result["error"]=repr(exc)
    finally:
        if ctx:
            try: ctx.close()
            except Exception: pass
        shutil.rmtree(profile,ignore_errors=True)
    write_json(output/f"{label}.json",result)
    print(json.dumps({"label":label,"status":result["status"],"counts":result.get("before",{}).get("counts"),
        "after":result.get("after",{}).get("counts"),"matched":result.get("matchedComparison"),"error":result.get("error")},ensure_ascii=True),flush=True)
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--only",nargs="+",choices=[x[0] for x in R2_PUBLIC_CASES],required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    results=[]
    with sync_playwright() as pw:
        for label,url in R2_PUBLIC_CASES:
            if label in args.only:
                results.append(run_case(pw,label,url,args.output))
    write_json(args.output/"summary.json",[{"label":r["label"],"status":r["status"],"counts":r.get("before",{}).get("counts"),"matchedComparison":r.get("matchedComparison"),"error":r.get("error")} for r in results])
    return 0 if all(r["status"]=="OBSERVED" for r in results) else 2

if __name__=="__main__":
    raise SystemExit(main())
