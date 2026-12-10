"""Bounded synthetic AI conversation soak; no account or live site data."""
import argparse, json, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION, cdp_platform_fonts, write_json

HTML = '''<!doctype html><meta charset="utf-8"><title>Synthetic conversation</title>
<style>main{height:500px;overflow:auto} article{padding:6px} button{position:fixed;right:4px;top:4px}</style>
<button id="control" onclick="window.clicks++">Interact</button><main id="conversation"></main>
<script>
window.clicks=0; window.rounds=0; window.created=0;
const main=document.querySelector('main');
window.timer=setInterval(()=>{
  window.rounds++;
  let p=main.lastElementChild?.querySelector('p');
  if (!p || window.rounds%4===1) {
    const a=document.createElement('article'); p=document.createElement('p');
    p.dataset.expected=(window.created++%2?'zh-Hans':'ja');
    p.append(document.createTextNode('')); a.append(p); main.append(a);
    if(main.children.length>50)main.firstElementChild.remove();
  }
  p.firstChild.data=(p.dataset.expected==='ja'?'日本語の文章を読み、動画を見て学びます。':'这个视频展示字体效果，我们今天继续学习。')+window.rounds;
  main.scrollTop=main.scrollHeight;
},500);
</script>'''


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--chromium',required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--seconds',type=int,default=120)
    args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    result={'status':'FAIL','checks':{},'samples':[],'seconds':args.seconds,'fixture':'synthetic chatgpt.com, routed locally'}
    try:
        with tempfile.TemporaryDirectory(prefix='cjkcf-conversation-') as tmp, sync_playwright() as pw:
            ctx=pw.chromium.launch_persistent_context(str(Path(tmp)/'profile'),executable_path=args.chromium,
                headless=False,chromium_sandbox=True,viewport={'width':1000,'height':800},
                args=[f'--disable-extensions-except={EXTENSION}',f'--load-extension={EXTENSION}'])
            try:
                ctx.route('**/*',lambda route: route.fulfill(status=200,content_type='text/html; charset=utf-8',body=HTML)
                          if route.request.url.startswith('https://chatgpt.com/') else route.abort())
                page=ctx.pages[0] if ctx.pages else ctx.new_page()
                errors=[]
                page.on('pageerror',lambda e: errors.append(str(e)))
                page.goto('https://chatgpt.com/c/synthetic?cjkcf_test=1',wait_until='domcontentloaded')
                page.locator('main p[data-cjkcf-applied="1"]').first.wait_for(timeout=20000)
                worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
                def diagnostics():
                    return worker.evaluate('''async()=>{const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
                      return (await chrome.tabs.sendMessage(tab.id,{type:'CJKCF_GET_DIAGNOSTICS'})).diagnostics}''')
                cdp=ctx.new_cdp_session(page)
                end=time.monotonic()+args.seconds
                clicks=0
                while time.monotonic()<end:
                    page.locator('#control').click(timeout=5000); clicks+=1
                    state=page.evaluate('''()=>({rounds,created,clicks,visible:document.querySelectorAll('main article').length,
                        scrollBottom:main.scrollHeight-main.scrollTop-main.clientHeight<4})''')
                    d=diagnostics()
                    state.update(queue=d.get('queueLength'),pending=d.get('pendingMutationRoots'),errors=d.get('lastError'),drops=d.get('counters',{}).get('queueDrops',0))
                    state['heap']=cdp.send('Runtime.getHeapUsage').get('usedSize')
                    result['samples'].append(state)
                    print(json.dumps({'phase':'running',**state}),flush=True)
                    page.wait_for_timeout(min(15000,max(100,int((end-time.monotonic())*1000))))
                page.evaluate('clearInterval(window.timer)')
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    d=diagnostics()
                    if d.get('queueLength')==0 and d.get('pendingMutationRoots')==0 and not d.get('pendingCharacterTimers'):break
                    page.wait_for_timeout(250)
                else: raise TimeoutError('extension queues did not drain')
                page.wait_for_timeout(500)
                result['checks']['correctLanguages']=page.evaluate('''()=>[...document.querySelectorAll('main p')].every(p=>p.dataset.cjkcfApplied==='1'&&p.dataset.cjkcfLanguage===p.dataset.expected)''')
                result['checks']['continuedStreaming']=page.evaluate('rounds')>=max(1,args.seconds)
                result['checks']['interactive']=page.evaluate('clicks')==clicks
                result['checks']['scrollFollows']=page.evaluate('main.scrollHeight-main.scrollTop-main.clientHeight<4')
                result['checks']['noWrappers']=page.locator('[data-cjkcf-wrapper]').count()==0
                result['checks']['noErrorsOrDrops']=not errors and all(not s['errors'] and s['drops']==0 for s in result['samples'])
                result['fonts']={lang:cdp_platform_fonts(page,f'main p[data-expected="{lang}"]') for lang in ('ja','zh-Hans')}
                expected={'ja':{'Noto Sans JP','Noto Sans CJK JP','Yu Gothic UI','Yu Gothic','Meiryo'},
                          'zh-Hans':{'Microsoft YaHei UI','Microsoft YaHei','Noto Sans CJK SC','Source Han Sans SC'}}
                result['checks']['actualFonts']=all(any(f.get('glyphCount',0)>0 and f.get('familyName') in expected[lang]
                    for f in sample.get('fonts',[])) for lang,sample in result['fonts'].items())
                result['checks']['boundedFixture']=page.locator('main article').count()<=50
                result['pageErrors']=errors
            finally:ctx.close()
        result['status']='PASS' if all(result['checks'].values()) and len(result['checks'])==8 else 'FAIL'
    except Exception as e: result['error']=repr(e)
    write_json(args.output/'conversation.json',result)
    print(json.dumps({'status':result['status'],'checks':result['checks'],'error':result.get('error')}),flush=True)
    return 0 if result['status']=='PASS' else 1

if __name__=='__main__': raise SystemExit(main())
