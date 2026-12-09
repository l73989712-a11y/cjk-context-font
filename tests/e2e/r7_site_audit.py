"""Summarize R7 site evidence without exporting page text."""
import argparse,json,collections
from pathlib import Path
def main():
    a=argparse.ArgumentParser()
    a.add_argument("directory",type=Path)
    args=a.parse_args()
    rows=[]
    for p in sorted(args.directory.glob("*.json")):
        if p.name in {"summary.json","audit.json"}:continue
        x=json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(x,dict) or "before" not in x:continue
        b=x["before"];visible=[r for r in b["rows"] if r["rendered"]]
        marked=[r for r in visible if r["direct"] or r["inherited"]]
        unmarked=[r for r in visible if not(r["direct"] or r["inherited"])]
        f=x.get("fontsBefore",[])
        families=collections.Counter()
        marked_families=collections.Counter()
        for r in f:
            for font in r.get("fonts",[]):
                if font.get("glyphCount",0)>0:
                    families[font.get("familyName","unknown")]+=1
                    if r.get("direct") or r.get("inherited"):marked_families[font.get("familyName","unknown")]+=1
        diag=x.get("diagnosticsBefore",{}).get("diagnostics",{})
        rows.append({"site":x["label"],"http":x.get("httpStatus"),"rendered":len(visible),"marked":len(marked),"coveragePct":round(100*len(marked)/max(1,len(visible)),2),"truncated":b["truncated"],"unmarkedTags":dict(collections.Counter(r["tag"] for r in unmarked).most_common(8)),"unmarkedComplex":sum(r["childCount"]>1 for r in unmarked),"unmarkedShortCJK":sum(r["cjkCount"]<=2 for r in unmarked),"languages":dict(collections.Counter(r["language"] for r in marked)),"fontSamples":len(f),"observedFontSamples":sum(r.get("status")=="OBSERVED" for r in f),"fontFamilies":dict(families),"markedFontFamilies":dict(marked_families),"settled":x.get("settleBefore",{}).get("settled"),"queueLength":diag.get("queueLength"),"pendingCharacterTimers":diag.get("pendingCharacterTimers"),"lastError":diag.get("lastError"),"drops":diag.get("counters",{}).get("queueDrops",0),"wrappers":b["wrappers"],"screenshot":x.get("screenshotCapture"),"rescan":x.get("matchedComparison")})
    (args.directory/"audit.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    for r in rows:print(json.dumps(r,ensure_ascii=True))
if __name__=="__main__":main()
