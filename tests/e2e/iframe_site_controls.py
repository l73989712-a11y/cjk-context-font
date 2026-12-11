"""Verify site and global controls in a cross-origin iframe with real extension runtime."""
import argparse, json, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION, serve_directory, write_json


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--chromium',help='Chromium executable; defaults to Playwright Chromium')
    parser.add_argument('--ci-no-sandbox',action='store_true',help='Only for isolated CI runners without user namespaces')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result={'status':'FAIL','checks':{}}
    checks=result['checks']
    try:
        with tempfile.TemporaryDirectory(prefix='cjkcf-frame-controls-') as tmp:
            root=Path(tmp); fixtures=root/'fixtures'; fixtures.mkdir()
            (fixtures/'parent.html').write_text('<meta charset="utf-8"><p id="top">日本語の動画を見ます</p><iframe id="child"></iframe>',encoding='utf-8')
            (fixtures/'child.html').write_text('<meta charset="utf-8"><p id="childtext">日本語のコメントです</p>',encoding='utf-8')
            with serve_directory(fixtures) as base, sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(root/'profile'),executable_path=args.chromium or pw.chromium.executable_path,headless=False,chromium_sandbox=not args.ci_no_sandbox,
                    args=[f'--disable-extensions-except={EXTENSION}',f'--load-extension={EXTENSION}'])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(base+'/parent.html')
                    page.locator('#child').evaluate('(e,url)=>e.src=url',base.replace('127.0.0.1','localhost')+'/child.html')
                    page.wait_for_function("document.querySelector('#top')?.dataset.cjkcfApplied==='1'",timeout=15000)
                    child=page.frame_locator('#child')
                    child.locator('#childtext[data-cjkcf-applied="1"]').wait_for(timeout=15000)
                    worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
                    def set_configs(configs):
                        worker.evaluate('siteConfigs=>chrome.storage.local.set({siteConfigs})',configs)
                    def wait(enabled_top,enabled_child):
                        top='true' if enabled_top else 'false'; sub='true' if enabled_child else 'false'
                        page.wait_for_function('(expected)=>document.documentElement.dataset.cjkcfEnabled===expected',arg=top,timeout=15000)
                        child.locator('html').wait_for(timeout=15000)
                        page.wait_for_timeout(1500)
                        return page.locator('html').get_attribute('data-cjkcf-enabled')==top and child.locator('html').get_attribute('data-cjkcf-enabled')==sub
                    checks['differentHosts']=page.evaluate('location.hostname')=='127.0.0.1' and child.locator('html').evaluate('()=>location.hostname')=='localhost'
                    set_configs({'127.0.0.1':{'enabled':False}})
                    checks['topDisableStopsChild']=wait(False,False) and child.locator('[data-cjkcf-applied]').count()==0
                    other=ctx.new_page()
                    other.goto(base.replace('127.0.0.1','localhost')+'/child.html')
                    other.locator('#childtext[data-cjkcf-applied="1"]').wait_for(timeout=15000)
                    checks['otherTopSiteUnaffected']=other.locator('html').get_attribute('data-cjkcf-enabled')=='true'
                    other.close()
                    page.reload()
                    page.locator('#child').evaluate('(e,url)=>e.src=url',base.replace('127.0.0.1','localhost')+'/child.html')
                    checks['disabledAfterReload']=wait(False,False) and child.locator('[data-cjkcf-applied]').count()==0
                    set_configs({'127.0.0.1':{'enabled':True},'localhost':{'enabled':False}})
                    checks['childOwnDisableRespected']=wait(True,False) and child.locator('[data-cjkcf-applied]').count()==0
                    set_configs({'127.0.0.1':{'enabled':True},'localhost':{'enabled':True}})
                    checks['bothReenabled']=wait(True,True) and child.locator('#childtext[data-cjkcf-applied="1"]').count()==1
                    worker.evaluate('()=>chrome.storage.sync.set({enabled:false})')
                    checks['globalDisable']=wait(False,False) and child.locator('[data-cjkcf-applied]').count()==0
                    worker.evaluate('()=>chrome.storage.sync.set({enabled:true})')
                    # A file:// top page has no content script by default. Its
                    # HTTP iframe must not guess the top host and start styling.
                    page.goto((fixtures/'parent.html').as_uri())
                    page.locator('#child').evaluate('(e,url)=>e.src=url',base.replace('127.0.0.1','localhost')+'/child.html')
                    child=page.frame_locator('#child')
                    child.locator('#childtext').wait_for(timeout=15000)
                    page.wait_for_timeout(4000)
                    checks['unknownTopStaysInactive']=child.locator('[data-cjkcf-applied]').count()==0
                finally:ctx.close()
        result['status']='PASS' if len(checks)==8 and all(checks.values()) else 'FAIL'
    except Exception as exc:result['error']=repr(exc)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    write_json(args.output,result)
    print(json.dumps(result),flush=True)
    return 0 if result['status']=='PASS' else 1

if __name__=='__main__':raise SystemExit(main())
