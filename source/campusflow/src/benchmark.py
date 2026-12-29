"""Independent reference, per-run audit records and a reproducible comparison."""
from agents import METHODS, CASES, Memory, Scheduler, scenario
from local_model import Model, ROOT
from collections import Counter
from statistics import mean
from pathlib import Path
import csv, json, sys, time

SEEDS = [17, 42, 93]


def reference(req):
    # Independent exhaustive oracle, never passed to the decision maker.
    candidates = [(r["seats"],r["id"]) for r in req["rooms"]
                  if r["open"] and r["id"]!=req["close"]
                  and min(r["seats"], r["pcs"] if req["lab"] else r["seats"])>=req["size"]]
    return min(candidates)[1] if candidates else "N"


def summarize(data):
    summary=[]
    for method in METHODS:
        group=[r for r in data if r["method"]==method]
        by_case=[[r for r in group if r["case"]==i] for i in range(len(CASES))]
        modes=[Counter(r["choice"] for r in g).most_common(1)[0][1] for g in by_case]
        summary.append(dict(method=method,correct=sum(r["correct"] for r in group),
            count=len(group),accuracy=round(100*mean(r["correct"] for r in group),1),
            consistency=round(100*sum(modes)/len(group),1),
            seconds=round(mean(r["seconds"] for r in group),3),
            steps=round(mean(r["steps"] for r in group),1),
            calls=round(mean(len(r["calls"]) for r in group),1),
            tokens=round(mean(r["tokens"] for r in group),1),
            hits=[sum(r["correct"] for r in g) for g in by_case]))
    return summary


def save_csv(path, rows):
    with open(path,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def benchmark(model, out, progress=lambda n:None):
    out.mkdir(exist_ok=True)
    records=[]
    with open(out/"traces.jsonl","w",encoding="utf8") as f:
        for j,seed in enumerate(SEEDS):
            for i in range(len(CASES)):
                for offset in range(len(METHODS)):
                    method=(offset+i+j)%len(METHODS)
                    req=scenario(i)
                    memory=Memory()
                    row=Scheduler(req,memory,model,seed).run(method)
                    memory.db.close()
                    answer=reference(req)
                    row.update(case=i,target=answer,correct=row["choice"]==answer and row["valid"])
                    f.write(json.dumps(row,ensure_ascii=False)+"\n")
                    f.flush()
                    records.append(row)
                    progress(len(records))
    summary=summarize(records)
    (out/"summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf8")
    save_csv(out/"comparison.csv",summary)
    save_csv(out/"runs.csv",[dict(case=r["case"]+1,title=r["request"]["title"],method=r["method"],seed=r["seed"],
            choice=r["choice"],target=r["target"],valid=r["valid"],correct=r["correct"],seconds=r["seconds"],
            steps=r["steps"],calls=len(r["calls"]),tokens=r["tokens"]) for r in records])
    return summary


if __name__=="__main__":
    with Model() as m:
        print(benchmark(m, ROOT/"rerun", lambda n:print(n,"/ 126",flush=True)))

