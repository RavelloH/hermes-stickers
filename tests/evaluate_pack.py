"""Evaluate a private labeled query set through the actual sticker service.
Cases are external JSON; no private pack or queries are bundled.
Each case supplies args, acceptable IDs, and optionally forbidden IDs.
"""
import argparse,json,statistics,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import manage
from importlib import import_module

def evaluate(service,cases):
    rows=[];times=[]
    service.snapshot()
    for case in cases:
        start=time.perf_counter()
        result=json.loads(service.handle(case["args"]))
        times.append((time.perf_counter()-start)*1000)
        ids=[x["id"] for x in result.get("candidates",[])]
        good=set(case["acceptable"]);bad=set(case.get("forbidden",[]))
        rows.append({"name":case["name"],"ids":ids,"positive":bool(good),"top1":bool(ids and ids[0] in good),"hit":bool(good.intersection(ids)),"bad":bool(bad.intersection(ids)),"bad_top1":bool(ids and ids[0] in bad),"rejected":not ids and "error" not in result,"error":result.get("error")})
    pos=[r for r in rows if r["positive"]];neg=[r for r in rows if not r["positive"]]
    summary={"positive":len(pos),"negative":len(neg),"top1":sum(r["top1"] for r in pos),"hit":sum(r["hit"] for r in pos),"bad_top1":sum(r["bad_top1"] for r in pos),"bad_candidates":sum(r["bad"] for r in pos),"rejected":sum(r["rejected"] for r in neg),"errors":sum(bool(r["error"]) for r in rows),"median_ms":round(statistics.median(times),3) if times else None}
    return {"summary":summary,"rows":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog",type=Path);p.add_argument("cases",type=Path);p.add_argument("--asset-root",type=Path);p.add_argument("--output",type=Path)
    a=p.parse_args()
    service=import_module(manage.load_package()+".service").StickerService(a.catalog,ROOT/"spec/taxonomy.json",asset_root=a.asset_root)
    cases=json.loads(a.cases.read_text(encoding="utf-8-sig"))
    if not isinstance(cases,list) or not cases:raise ValueError("Expected nonempty case array")
    report=evaluate(service,cases)
    if a.output:a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report["summary"],ensure_ascii=False))
    for r in report["rows"]:
        if r["error"] or r["bad"] or (r["positive"] and not r["top1"]) or (not r["positive"] and not r["rejected"]):print(r["name"],r["ids"],r["error"] or "")
if __name__=="__main__":main()
