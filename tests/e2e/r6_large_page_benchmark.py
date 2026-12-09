"""R6 large-page probe: isolated profiles, localhost fixture, extension off/on.
Measures independently reported long tasks and extension diagnostic scan duration.
No network, no real chat content, no Chrome user profile.
"""
import argparse, contextlib, functools, http.server, json, shutil, tempfile, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "dist" / "chromium"
SIZES = (800, 3000)
REPEATS = 2
INIT = r"""() => {
  window.__probe = {longtasks: [], ticks: 0, maxGapMs: 0};
  try {
    const observer = new PerformanceObserver(list => {
      for (const e of list.getEntries()) window.__probe.longtasks.push({startTime:e.startTime,duration:e.duration});
    });
    observer.observe({type:'longtask', buffered:true});
    window.__probe.observer = observer;
  } catch (e) { window.__probe.longtaskError = String(e); }
  let last = performance.now();
  setInterval(() => { const now=performance.now(); window.__probe.maxGapMs=Math.max(window.__probe.maxGapMs,now-last); window.__probe.ticks++; last=now; }, 50);
}"""

@contextlib.contextmanager
def server(directory):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try: yield f"http://127.0.0.1:{httpd.server_port}"
    finally: httpd.shutdown(); httpd.server_close(); thread.join()

def fixture(count):
    items=[]
    for i in range(count):
        text = "日本語の文章を読み、動画を見て学びます。" if i % 2 == 0 else "这个视频展示字体效果，我们今天继续学习。"
        items.append(f'<article><div><p id="p{i}">{text}</p></div></article>')
    return "<!doctype html><html lang='zh-CN'><head><meta charset='UTF-8'><title>synthetic CJK probe</title></head><body><main>"+"".join(items)+"</main></body></html>"

def trial(pw, url, on, executable):
    profile=Path(tempfile.mkdtemp(prefix="cjkcf-r6-profile-"))
    ctx=None
    try:
        args=["--no-first-run","--no-default-browser-check","--no-proxy-server"]
        if on: args += [f"--disable-extensions-except={EXT}",f"--load-extension={EXT}"]
        ctx=pw.chromium.launch_persistent_context(user_data_dir=str(profile),executable_path=executable,headless=False,
                chromium_sandbox=True,viewport={"width":1280,"height":720},args=args)
        page=ctx.pages[0] if ctx.pages else ctx.new_page()
        page.add_init_script(f"({INIT})();")
        t=time.perf_counter()
        page.goto(url,wait_until="domcontentloaded",timeout=30000)
        dom_ms=round((time.perf_counter()-t)*1000,2)
        if on:
            if not ctx.service_workers: ctx.wait_for_event("serviceworker",timeout=10000)
            page.wait_for_function("""() => {
              const s=document.documentElement.dataset.cjkcfR1Diagnostics;
              if (!s) return false;
              const d=JSON.parse(s);
              return d.queueLength===0 && d.pendingMutationRoots===0 && (d.counters?.scanRoots||0)>0;
            }""", timeout=45000)
        page.wait_for_timeout(1800)
        info=page.evaluate("""() => {
          const raw=document.documentElement.dataset.cjkcfR1Diagnostics;
          const p=window.__probe;
          return {diagnostics:raw?JSON.parse(raw):null,
            applied:document.querySelectorAll('p[data-cjkcf-applied="1"]').length,
            ja:document.querySelectorAll('p[data-cjkcf-language="ja"]').length,
            zh:document.querySelectorAll('p[data-cjkcf-language="zh-Hans"]').length,
            wrapped:document.querySelectorAll('[data-cjkcf-wrapper="1"]').length,
            probe:{longtasks:p.longtasks,maxGapMs:p.maxGapMs,ticks:p.ticks,longtaskError:p.longtaskError||null},
            paragraphs:document.querySelectorAll('main p').length};
        }""")
        info.update({"domContentLoadedMs":dom_ms,"extension":on,
                     "elapsedMs":round((time.perf_counter()-t)*1000,2),
                     "workerCount":len(ctx.service_workers)})
        return info
    finally:
        if ctx: ctx.close()
        shutil.rmtree(profile,ignore_errors=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--chromium",required=True)
    args=parser.parse_args()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    result={"method":"local synthetic static DOM, isolated profiles, no network","sizes":SIZES,"repeats":REPEATS,"runs":[]}
    try:
        with tempfile.TemporaryDirectory(prefix="cjkcf-r6-fixture-") as folder:
            folder=Path(folder)
            for size in SIZES: (folder/f"large-{size}.html").write_text(fixture(size),encoding="utf-8")
            with server(folder) as base, sync_playwright() as pw:
                for size in SIZES:
                    for rep in range(REPEATS):
                        for on in ([False,True] if rep%2==0 else [True,False]):
                            row=trial(pw,f"{base}/large-{size}.html?cjkcf_test=1",on,args.chromium)
                            row.update({"size":size,"repeat":rep+1})
                            result["runs"].append(row)
                            diag=row.get("diagnostics") or {}
                            print(json.dumps({"size":size,"repeat":rep+1,"on":on,"applied":row["applied"],
                              "longestScanMs":diag.get("longestScanMs"),"maxGapMs":row["probe"]["maxGapMs"],
                              "longtaskCount":len(row["probe"]["longtasks"])},ensure_ascii=False),flush=True)
        result["status"]="COMPLETE"
    except Exception as exc:
        result["status"]="INCOMPLETE"; result["error"]=repr(exc)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("saved",str(args.output),"status",result["status"],flush=True)
    return 0 if result["status"]=="COMPLETE" else 1
if __name__=="__main__": raise SystemExit(main())
