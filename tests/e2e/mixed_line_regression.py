"""Real-extension regression for conflicting languages in one text node."""
import argparse,json,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION,serve_directory,write_json

JA='日本語の文章を読みます。'
ZH='这个视频真的很好看。'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--chromium');ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--ci-no-sandbox',action='store_true',help='Only for isolated CI runners without user namespaces')
    a=ap.parse_args();checks={};result={'status':'FAIL','checks':checks}
    try:
        with tempfile.TemporaryDirectory(prefix='cjkcf-mixed-lines-') as tmp:
            root=Path(tmp);fixtures=root/'fixtures';fixtures.mkdir()
            (fixtures/'index.html').write_text(f'''<meta charset="utf-8"><p id="mixed">{JA}\n{ZH}</p>
              <p id="mixedBr">{JA}<br>{ZH}</p><p id="sameBr">{JA}<br>日本語の動画を見ます。</p>
              <p id="same">{JA}\n日本語の動画を見ます。</p><p id="dynamic">{JA}</p>
              <p id="explicit" lang="ja">{JA}\n{ZH}</p>''',encoding='utf-8')
            with sync_playwright() as pw,serve_directory(fixtures) as base:
                ctx=pw.chromium.launch_persistent_context(str(root/'profile'),executable_path=a.chromium or pw.chromium.executable_path,headless=False,chromium_sandbox=not a.ci_no_sandbox,
                    args=[f'--disable-extensions-except={EXTENSION}',f'--load-extension={EXTENSION}'])
                try:
                    page=ctx.pages[0] if ctx.pages else ctx.new_page();page.goto(base+'/index.html')
                    page.locator('#same[data-cjkcf-language="ja"]').wait_for(timeout=15000)
                    page.wait_for_timeout(1200)
                    checks['conflictingLinesLeftUnchanged']=page.locator('#mixed').get_attribute('data-cjkcf-applied') is None
                    checks['conflictingBrLinesLeftUnchanged']=page.locator('#mixedBr').get_attribute('data-cjkcf-applied') is None and page.locator('#mixedBr br').count()==1
                    checks['sameBrLinesStillApplied']=page.locator('#sameBr').get_attribute('data-cjkcf-language')=='ja'
                    checks['sameLanguageStillApplied']=page.locator('#same').get_attribute('data-cjkcf-language')=='ja'
                    checks['authoredLanguageHonored']=page.locator('#explicit').get_attribute('data-cjkcf-language')=='ja'
                    checks['textAndStructurePreserved']=page.locator('#mixed').evaluate('(e,text)=>e.textContent===text && e.childNodes.length===1',JA+'\n'+ZH)
                    page.locator('#dynamic').evaluate('(e,text)=>e.firstChild.data=text',JA+'\n'+ZH)
                    page.wait_for_timeout(1800)
                    checks['streamConflictClearsStale']=page.locator('#dynamic').get_attribute('data-cjkcf-applied') is None
                    page.locator('#dynamic').evaluate('(e,text)=>e.firstChild.data=text',ZH)
                    page.wait_for_function("document.querySelector('#dynamic')?.dataset.cjkcfLanguage==='zh-Hans'",timeout=15000)
                    checks['streamSingleLanguageRestored']=True
                    worker=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
                    page.locator('#mixed').dispatch_event('contextmenu',{'bubbles':True,'composed':True})
                    worker.evaluate('''async()=>{const [t]=await chrome.tabs.query({active:true,currentWindow:true});
                      return chrome.tabs.sendMessage(t.id,{type:'CJKCF_CONTEXT_COMMAND',action:'apply',language:'zh-Hans',persist:false},{frameId:0})}''')
                    page.wait_for_timeout(1200)
                    checks['manualOverrideHonored']=page.locator('#mixed').get_attribute('data-cjkcf-manual-language')=='zh-Hans' and page.locator('#mixed').get_attribute('data-cjkcf-language')=='zh-Hans'
                    checks['noGeneratedWrappers']=page.locator('[data-cjkcf-wrapper]').count()==0
                finally:ctx.close()
        result['status']='PASS' if len(checks)==10 and all(checks.values()) else 'FAIL'
    except Exception as e:result['error']=repr(e)
    a.output.parent.mkdir(parents=True,exist_ok=True);write_json(a.output,result)
    print(json.dumps(result),flush=True);return 0 if result['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
