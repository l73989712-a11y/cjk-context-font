"""Bounded real YouTube CJK-comment font observation, in a disposable profile.

No sign-in, no bypass, no postings. Hash full sample text for matching; save
only a short prefix for diagnosis. Exact same text/path required for pairs.
"""
from __future__ import annotations
import argparse,hashlib,json,shutil,tempfile,urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import write_json
from r2_quality_harness import launch_context
from r3_site_evidence import settle

QUERIES=["日本の風景 紅葉","日本語 発音 練習"]
SNAPSHOT=r"""() => {
 const rows=[],seen=new Set();
 const kana=/[\u3041-\u3096\u30a1-\u30fa]/u;
 function path(e){const a=[];for(;e;e=e.parentElement){let n=1;for(let p=e.previousElementSibling;p;p=p.previousElementSibling)if(p.localName===e.localName)n++;a.unshift(CSS.escape(e.localName)+':nth-of-type('+n+')')}return a.join('>')}
 const comments=[...document.querySelectorAll('ytd-comment-thread-renderer #content-text')];
 for(const body of comments.slice(0,24)){
   const w=document.createTreeWalker(body,NodeFilter.SHOW_TEXT);
   while(w.nextNode()){
     const t=w.currentNode,e=t.parentElement,text=(t.nodeValue||'').trim();
     if(!e||!kana.test(text)||text.length<4||seen.has(e)||rows.length>=12)continue;
     const r=document.createRange();r.selectNodeContents(t);
     if(getComputedStyle(e).visibility!=='visible'||!Array.from(r.getClientRects()).some(b=>b.width>0&&b.height>0))continue;
     seen.add(e);
     const owner=e.closest('[data-cjkcf-applied="1"]');
     rows.push({selector:path(e),text,nodeIndex:Array.from(e.childNodes).indexOf(t),
       marked:e.dataset.cjkcfApplied==='1',inherited:!!owner&&owner!==e,
       language:owner?.dataset.cjkcfLanguage||null,fontFamily:getComputedStyle(e).fontFamily});
   }
 }
 return {threads:document.querySelectorAll('ytd-comment-thread-renderer').length,bodyElements:comments.length,rows};
}"""
def sample(page):
    data=page.evaluate(SNAPSHOT)
    c=page.context.new_cdp_session(page)
    try:
        c.send("DOM.enable");c.send("CSS.enable")
        root=c.send("DOM.getDocument",{"depth":0})["root"]["nodeId"]
        for row in data["rows"]:
            raw=row.pop("text")
            row["textHash"]=hashlib.sha256(raw.encode()).hexdigest()
            row["prefix"]=raw[:20]
            try:
                node=c.send("DOM.querySelector",{"nodeId":root,"selector":row["selector"]})["nodeId"]
                row["fonts"]=c.send("CSS.getPlatformFontsForNode",{"nodeId":node})["fonts"] if node else []
            except Exception as e:row.update(fonts=[],fontError=repr(e))
    finally:c.detach()
    return data
def match(a,b):
    def index(x):return {(r["selector"],r["nodeIndex"],r["textHash"]):r for r in x["rows"]}
    aa,bb=index(a),index(b)
    return [{"off":aa[k],"on":bb[k]} for k in sorted(aa.keys()&bb.keys())]
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r4-yt-"));result={"status":"BLOCKED","attempts":[],"scope":"first 24 visible/light-DOM comment bodies, up to 12 kana-bearing text elements; not whole-site accuracy"}
    try:
        with sync_playwright() as pw:
            ctx=launch_context(pw,profile,extension=True)
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                for query in QUERIES:
                    a={"query":query};result["attempts"].append(a)
                    try:
                        page.goto("https://www.youtube.com/results?search_query="+urllib.parse.quote(query),wait_until="domcontentloaded",timeout=20000)
                        page.locator("a#video-title").first.wait_for(state="attached",timeout=10000)
                        choices=page.locator("a#video-title").evaluate_all("""els=>els.slice(0,12).map(e=>({title:e.textContent.trim(),href:e.getAttribute('href')})).filter(x=>x.href?.startsWith('/watch?')&&/[\u3041-\u3096\u30a1-\u30fa]/u.test(x.title))""")
                        if not choices:a["reason"]="no matching video title";continue
                        a["video"]="https://www.youtube.com"+choices[0]["href"].split("&")[0]
                        page.goto(a["video"],wait_until="domcontentloaded",timeout=20000)
                        page.locator("html[data-cjkcf-enabled='true']").wait_for(state="attached",timeout=10000)
                        worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker",timeout=5000)
                        page.locator("#comments").first.scroll_into_view_if_needed(timeout=8000)
                        page.locator("ytd-comment-thread-renderer #content-text").first.wait_for(state="attached",timeout=12000)
                        a["initialSettle"]=settle(page,worker,budget_seconds=5)
                        a["initial"]=sample(page)
                        if not a["initial"]["rows"]:a["reason"]="no kana-bearing body samples";continue
                        worker.evaluate("()=>chrome.storage.sync.set({enabled:false})")
                        page.locator("html[data-cjkcf-enabled='false']").wait_for(state="attached",timeout=10000)
                        page.wait_for_timeout(500);a["off"]=sample(page)
                        worker.evaluate("()=>chrome.storage.sync.set({enabled:true})")
                        page.locator("html[data-cjkcf-enabled='true']").wait_for(state="attached",timeout=10000)
                        a["onSettle"]=settle(page,worker,budget_seconds=6);a["on"]=sample(page)
                        a["pairs"]=match(a["off"],a["on"])
                        if a["pairs"]:
                            pair=a["pairs"][0]
                            try:
                                page.locator(pair["on"]["selector"]).screenshot(path=str(args.output/"comment-on.png"),timeout=3000)
                                a["screenshotCapture"]="PASS"
                            except Exception as e:a["screenshotCapture"]=repr(e)
                            result["status"]="OBSERVED";break
                        a["reason"]="no exact matched text samples"
                    except Exception as e:a["error"]=repr(e)
            finally:ctx.close()
    except Exception as e:result["error"]=repr(e)
    finally:shutil.rmtree(profile,ignore_errors=True)
    write_json(args.output/"youtube-comment.json",result)
    print(json.dumps({"status":result["status"],"attempts":[{"query":a["query"],"video":a.get("video"),"threads":a.get("initial",{}).get("threads"),"samples":len(a.get("initial",{}).get("rows",[])),"pairs":len(a.get("pairs",[])),"reason":a.get("reason"),"error":a.get("error")} for a in result["attempts"]]},ensure_ascii=True),flush=True)
    return 0 if result["status"]=="OBSERVED" else 2
if __name__=="__main__":raise SystemExit(main())
