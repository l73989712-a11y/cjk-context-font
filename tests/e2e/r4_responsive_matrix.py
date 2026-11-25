"""R4 responsive viewport matrix, reuse the exact 32 controlled assertions."""
from __future__ import annotations
import argparse,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright
from r1_harness import FIXTURES,serve_directory,write_json
from r4_browser_matrix import run
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    result=[]
    paths={"chromium":os.environ.get("CHROMIUM_PATH"),"edge":r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"}
    with sync_playwright() as pw,serve_directory(FIXTURES) as base:
        for width,height in [(390,844),(768,900)]:
            for name,exe in paths.items():
                out=args.output/f"{name}-{width}";out.mkdir(exist_ok=True)
                r=run(pw,name,exe,base+"/r4_layout_matrix.html?cjkcf_test=1",out,viewport={"width":width,"height":height})
                result.append(r);write_json(args.output/"responsive.json",result)
                print(json.dumps({"browser":name,"viewport":r.get("viewport"),"status":r["status"],"checks":len(r.get("checks",{})),"failed":[k for k,v in r.get("checks",{}).items() if not v],"error":r.get("error")}),flush=True)
    return 1 if any(r["status"]=="FAIL" for r in result) else 2 if any(r["status"]!="PASS" for r in result) else 0
if __name__=="__main__":raise SystemExit(main())
