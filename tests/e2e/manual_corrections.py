"""Exercise correction commands through the real extension in a disposable profile."""
import argparse, json, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION, serve_directory, write_json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--chromium', required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    result = {'status': 'FAIL', 'checks': {}}
    checks = result['checks']
    try:
        with tempfile.TemporaryDirectory(prefix='cjkcf-manual-') as tmp:
            root = Path(tmp)
            fixtures = root / 'fixtures'
            fixtures.mkdir()
            (fixtures / 'index.html').write_text('''<!doctype html><meta charset="utf-8">
                <p id="manual">日本語の動画を見ます</p>
                <p id="selection">日本語の動画を見ます</p>
                <p id="persist">日本語の動画を見ます</p>
                <pre><span id="code">日本語の動画を見ます</span></pre>
                <ruby><span id="ruby">日本語</span><rt>にほんご</rt></ruby>
                <div contenteditable="true"><span id="editable">日本語の動画を見ます</span></div>
                <div data-cjkcf-ignore="true"><span id="ignored">日本語の動画を見ます</span></div>
                <a id="outerLink" href="#x"><span id="innerJa">残酷な天使のテーゼ</span></a>
                <p id="rubyHost">朝4時から<ruby data-kt-generated="true">モード<rt>mode</rt></ruby>で勉強する</p>''', encoding='utf-8')
            with sync_playwright() as pw, serve_directory(fixtures) as base:
                ctx = pw.chromium.launch_persistent_context(str(root/'profile'), executable_path=args.chromium,
                    headless=False, chromium_sandbox=True,
                    args=[f'--disable-extensions-except={EXTENSION}', f'--load-extension={EXTENSION}'])
                try:
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(base + '/index.html?cjkcf_test=1')
                    page.locator('#manual[data-cjkcf-applied="1"]').wait_for(timeout=15000)
                    worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
                    def command(selector, action, **kwargs):
                        page.locator(selector).dispatch_event('contextmenu', {'bubbles': True, 'composed': True})
                        return worker.evaluate('''async payload=>{
                          const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
                          return chrome.tabs.sendMessage(tab.id,{type:'CJKCF_CONTEXT_COMMAND',...payload});
                        }''', {'action': action, **kwargs})
                    command('#manual', 'apply', language='zh-Hans', persist=False)
                    page.wait_for_timeout(700)
                    checks['temporaryApplied'] = page.locator('#manual').get_attribute('data-cjkcf-manual-language') == 'zh-Hans'
                    command('#manual', 'clear-manual')
                    page.wait_for_timeout(700)
                    checks['temporaryClear'] = page.locator('#manual').get_attribute('data-cjkcf-manual-language') is None
                    page.locator('#selection').evaluate('''e=>{const r=document.createRange();r.setStart(e.firstChild,0);r.setEnd(e.firstChild,3);const s=getSelection();s.removeAllRanges();s.addRange(r)}''')
                    command('#selection', 'apply', language='zh-Hans', persist=False)
                    page.wait_for_timeout(500)
                    checks['selectionApplied'] = page.locator('#selection [data-cjkcf-manual-language="zh-Hans"]').count() == 1
                    checks['selectionTextPreserved'] = page.locator('#selection').inner_text() == '日本語の動画を見ます'
                    command('#selection [data-cjkcf-wrapper]', 'clear-manual')
                    page.wait_for_timeout(500)
                    checks['selectionClear'] = (
                        page.locator('#selection [data-cjkcf-manual-language]').count() == 0
                        and page.locator('#selection [data-cjkcf-wrapper]').count() == 0
                        and page.locator('#selection').inner_text() == '日本語の動画を見ます'
                    )
                    command('#persist', 'apply', language='zh-Hans', persist=True)
                    page.wait_for_timeout(1200)
                    rules = worker.evaluate("async()=> (await chrome.storage.local.get('siteRules')).siteRules || []")
                    checks['ruleSaved'] = any(r.get('selector') == '#persist' and r.get('language') == 'zh-Hans' for r in rules)
                    page.reload()
                    page.wait_for_function("document.querySelector('#persist')?.dataset.cjkcfLanguage==='zh-Hans'", timeout=12000)
                    checks['ruleSurvivesReload'] = True
                    command('#persist', 'remove-matching-rules')
                    page.wait_for_timeout(1200)
                    rules = worker.evaluate("async()=> (await chrome.storage.local.get('siteRules')).siteRules || []")
                    checks['ruleRemoved'] = not any(r.get('selector') == '#persist' for r in rules)
                    command('#manual', 'save-dictionary', language='zh-Hans', scope='site')
                    page.wait_for_timeout(1200)
                    dict_entries = worker.evaluate("async()=> (await chrome.storage.local.get('dictionaryEntries')).dictionaryEntries || []")
                    checks['dictionarySaved'] = any(d.get('term') == '日本語の動画を見ます' and d.get('language') == 'zh-Hans' for d in dict_entries)
                    command('#manual', 'remove-matching-dictionary')
                    page.wait_for_timeout(1200)
                    dict_entries = worker.evaluate("async()=> (await chrome.storage.local.get('dictionaryEntries')).dictionaryEntries || []")
                    checks['dictionaryRemoved'] = not any(d.get('term') == '日本語の動画を見ます' for d in dict_entries)
                    for ident in ('code', 'ruby', 'editable', 'ignored'):
                        command('#'+ident, 'apply', language='zh-Hans', persist=False)
                    page.wait_for_timeout(500)
                    checks['protectedUnchanged'] = page.evaluate("""()=>['code','ruby','editable','ignored'].every(id=>{
                      const e=document.getElementById(id);return !e.hasAttribute('data-cjkcf-manual-language') && !e.querySelector('[data-cjkcf-wrapper]')
                    })""")
                    command('#manual', 'inspect')
                    page.wait_for_timeout(300)
                    inspect_toast = page.evaluate("()=>document.getElementById('cjkcf-toast-host')?.shadowRoot?.textContent || ''")
                    checks['inspectAppliedToast'] = '识别结果：日文' in inspect_toast
                    checks['inspectShowsFontStatus'] = '字体' in inspect_toast
                    command('#code', 'inspect')
                    page.wait_for_timeout(300)
                    protected_toast = page.evaluate("()=>document.getElementById('cjkcf-toast-host')?.shadowRoot?.textContent || ''")
                    checks['inspectProtectedToast'] = '受保护区域' in protected_toast
                    command('#outerLink', 'inspect')
                    page.wait_for_timeout(300)
                    outer_toast = page.evaluate("()=>document.getElementById('cjkcf-toast-host')?.shadowRoot?.textContent || ''")
                    checks['inspectFindsAppliedDescendant'] = '识别结果：日文' in outer_toast
                    checks['rubyHostParentStyledSafely'] = (
                        page.locator('#rubyHost').get_attribute('data-cjkcf-language') == 'ja'
                        and page.locator('#rubyHost ruby[data-cjkcf-applied], #rubyHost ruby [data-cjkcf-applied]').count() == 0
                        and page.locator('#rubyHost rt').inner_text() == 'mode'
                    )
                    command('#rubyHost', 'inspect')
                    page.wait_for_timeout(300)
                    ruby_host_toast = page.evaluate("()=>document.getElementById('cjkcf-toast-host')?.shadowRoot?.textContent || ''")
                    checks['inspectRubyHostApplied'] = '识别结果：日文' in ruby_host_toast
                    worker.evaluate("""async()=>{const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
                      return chrome.tabs.sendMessage(tab.id,{type:'CJKCF_TOGGLE_SITE'});}""")
                    page.wait_for_function("document.documentElement.dataset.cjkcfEnabled==='false'", timeout=8000)
                    checks['toggleSiteOff'] = page.locator('#manual[data-cjkcf-applied="1"]').count() == 0
                    worker.evaluate("""async()=>{const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
                      return chrome.tabs.sendMessage(tab.id,{type:'CJKCF_TOGGLE_SITE'});}""")
                    page.wait_for_function("document.documentElement.dataset.cjkcfEnabled==='true'", timeout=8000)
                    page.locator('#manual[data-cjkcf-applied="1"]').wait_for(timeout=8000)
                    checks['toggleSiteOn'] = True
                    command('#manual', 'apply', language='zh-Hans', persist=False)
                    page.wait_for_timeout(400)
                    cleared = worker.evaluate('''async()=>{const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
                      return chrome.tabs.sendMessage(tab.id,{type:'CJKCF_CLEAR_ALL_MANUAL'},{frameId:0});}''')
                    page.wait_for_timeout(500)
                    checks['clearAllManualWorks'] = bool(cleared and cleared.get('ok') and cleared.get('cleared', 0) >= 1 and page.locator('[data-cjkcf-manual-language]').count() == 0)
                finally:
                    ctx.close()
    except Exception as e:
        result['error'] = repr(e)
    result['status'] = 'PASS' if len(checks) == 20 and all(checks.values()) and not result.get('error') else 'FAIL'
    write_json(args.output / 'manual.json', result)
    print(json.dumps(result, ensure_ascii=True), flush=True)
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
