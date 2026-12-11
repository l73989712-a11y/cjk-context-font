"""Bounded public embed observation in isolated profiles; no sign-in or posting."""
import argparse, json, tempfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION, serve_directory, write_json

SNAPSHOT="""()=>({enabled:document.documentElement?.dataset.cjkcfEnabled||null,
  marked:document.querySelectorAll('[data-cjkcf-applied="1"]').length,
  cjk:(document.body?.innerText||'').match(/[\\u3400-\\u9fff\\u3040-\\u30ff\\uac00-\\ud7af]/g)?.length||0})"""

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--chromium',required=True);ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    records=[]
    with tempfile.TemporaryDirectory(prefix='cjkcf-public-frame-') as tmp, sync_playwright() as pw:
        root=Path(tmp);fixtures=root/'fixtures';fixtures.mkdir()
        (fixtures/'embed.html').write_text('''<meta charset="utf-8"><p>日本語の動画です。</p>
          <iframe width="500" height="280" src="https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?hl=ja"></iframe>
          <iframe width="500" height="280" src="https://player.bilibili.com/player.html?bvid=BV1GJ411x7h7"></iframe>''',encoding='utf-8')
        with serve_directory(fixtures) as base:
            for label,url in [('embedded-players',base+'/embed.html'),('bilibili-video','https://www.bilibili.com/video/BV1GJ411x7h7'),('youtube-video','https://www.youtube.com/watch?v=dQw4w9WgXcQ')]:
                row={'label':label,'status':'INCONCLUSIVE'}
                ctx=pw.chromium.launch_persistent_context(str(root/('profile-'+label)),executable_path=args.chromium,
                    headless=False,chromium_sandbox=True,viewport={'width':1100,'height':800},
                    args=[f'--disable-extensions-except={EXTENSION}',f'--load-extension={EXTENSION}'])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    response=page.goto(url,wait_until='domcontentloaded',timeout=35000)
                    row['http']=response.status if response else None
                    page.wait_for_timeout(8000)
                    worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker',timeout=10000)
                    host=urlsplit(page.url).hostname
                    def sample():
                        snapshots=[]
                        for f in page.frames:
                            try:
                                u=urlsplit(f.url)
                                if u.scheme not in ('http','https'):continue
                                snapshots.append({'host':u.hostname,'top':f==page.main_frame,**f.evaluate(SNAPSHOT)})
                            except Exception:pass
                        return snapshots
                    row['on']=sample()
                    worker.evaluate('host=>chrome.storage.local.set({siteConfigs:{[host]:{enabled:false}}})',host)
                    page.wait_for_timeout(3500);row['off']=sample()
                    worker.evaluate('host=>chrome.storage.local.set({siteConfigs:{[host]:{enabled:true}}})',host)
                    page.wait_for_timeout(3500);row['restored']=sample()
                    row['checks']={'topStopped':any(x['top'] and x['enabled']=='false' and x['marked']==0 for x in row['off']),
                      'allObservedStopped':all(x['enabled']=='false' and x['marked']==0 for x in row['off'] if x['enabled'] is not None),
                      'topRestored':any(x['top'] and x['enabled']=='true' for x in row['restored'])}
                    observed={x['host'] for x in row['on'] if not x['top'] and x['host']!=host and x['cjk']>0 and x['marked']>0}
                    row['thirdPartyCjkFrames']=sum(1 for x in row['on'] if not x['top'] and x['host'] in observed and x['marked']>0)
                    row['checks']['thirdPartyStopped']=bool(observed) and all(any(x['host']==h and x['enabled']=='false' and x['marked']==0 for x in row['off']) for h in observed)
                    row['checks']['thirdPartyRestored']=bool(observed) and all(any(x['host']==h and x['enabled']=='true' and x['marked']>0 for x in row['restored']) for h in observed)
                    row['status']='OBSERVED' if row['thirdPartyCjkFrames'] and all(row['checks'].values()) else 'INCONCLUSIVE'
                    page.screenshot(path=str(args.output/(label+'.png')))
                except Exception as exc:row['error']=repr(exc)[:250]
                finally:ctx.close()
                records.append(row);print(json.dumps(row,ensure_ascii=True),flush=True)
    write_json(args.output/'frames.json',{'cases':records})
    return 0 if any(x['status']=='OBSERVED' for x in records) else 2
if __name__=='__main__':raise SystemExit(main())
