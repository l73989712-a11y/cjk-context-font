"""One public, synthetic prompt per AI site in isolated profiles; no login or challenge bypass."""
import argparse, json, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import EXTENSION, write_json

PROMPT='请仅输出两行示例：日本語の文章を読みます。这个视频真的很好看。'
SITES=[('chatgpt','https://chatgpt.com/','textarea#mobile-composer-prompt','[data-message-author-role="assistant"]'),
       ('gemini','https://gemini.google.com/','[role="textbox"][contenteditable="true"]','model-response, .model-response-text')]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--chromium',required=True);ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--only',choices=['chatgpt','gemini'],help='Limit the number of synthetic prompts sent')
    args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True);results=[]
    with tempfile.TemporaryDirectory(prefix='cjkcf-live-ai-') as tmp, sync_playwright() as pw:
        for label,url,input_selector,answer_selector in SITES:
            if args.only and label!=args.only:continue
            row={'site':label,'status':'BLOCKED','submitted':False,'prompt':'fixed synthetic multilingual sample'}
            ctx=pw.chromium.launch_persistent_context(str(Path(tmp)/label),executable_path=args.chromium,
                headless=False,chromium_sandbox=True,viewport={'width':1366,'height':900},
                args=[f'--disable-extensions-except={EXTENSION}',f'--load-extension={EXTENSION}'])
            try:
                page=ctx.pages[0] if ctx.pages else ctx.new_page();response=page.goto(url,wait_until='domcontentloaded',timeout=30000)
                row['http']=response.status if response else None
                page.wait_for_timeout(4000)
                if row['http'] and row['http']>=400:row['reason']='HTTP error';continue
                box=page.locator(input_selector).first
                if not box.is_visible():row['reason']='prompt input unavailable';continue
                box.fill(PROMPT);box.press('Enter');row['submitted']=True
                deadline=time.monotonic()+70
                while time.monotonic()<deadline:
                    page.wait_for_timeout(1000)
                    if page.locator(answer_selector).count()>0 and page.locator(answer_selector).last.inner_text().strip():break
                    if page.locator('input[type="password"]').count()>0:break
                answers=page.locator(answer_selector)
                if not answers.count() or not answers.last.inner_text().strip():
                    row['reason']='no assistant response observed; login, challenge or service restrictions may apply'
                else:
                    # Allow a short streaming tail; this is one bounded sample, not a quality score.
                    page.wait_for_timeout(8000)
                    answer=answers.last
                    row['observation']=answer.evaluate('''e=>({chars:e.innerText.length,
                      languages:[...e.querySelectorAll('[data-cjkcf-applied="1"]')].reduce((a,n)=>{let k=n.dataset.cjkcfLanguage;a[k]=(a[k]||0)+1;return a},{}),
                      wrappers:e.querySelectorAll('[data-cjkcf-wrapper="1"]').length,
                      textPresent:!!e.innerText.trim(),
                      textStructure:[...e.querySelectorAll('p,span')].filter(n=>n.childNodes.length&&n.childNodes.length<5&&n.textContent.trim())
                        .slice(0,12).map(n=>({tag:n.tagName,text:n.textContent.trim().slice(0,100),children:[...n.childNodes].map(c=>c.nodeName),
                          own:n.dataset.cjkcfLanguage||null,inherited:n.closest('[data-cjkcf-language]')?.dataset.cjkcfLanguage||null}))})''')
                    row['status']='OBSERVED'
                page.screenshot(path=str(args.output/(label+'.png')))
            except Exception as exc:row['reason']=repr(exc)[:220]
            finally:
                ctx.close();results.append(row);print(json.dumps(row),flush=True)
    write_json(args.output/'summary.json',{'cases':results})
    return 0 if any(r['status']=='OBSERVED' for r in results) else 2

if __name__=='__main__':raise SystemExit(main())
