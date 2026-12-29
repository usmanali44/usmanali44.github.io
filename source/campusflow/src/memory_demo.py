"""Controlled episodic experiment, independent of the submitted comparison."""
from agents import Scheduler, Memory, scenario
from local_model import ROOT, Model
import json, tempfile
from pathlib import Path


def demonstrate(model):
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for label in ["First request","Repeat after reopening SQLite"]:
            db=Memory(Path(tmp)/"episode.sqlite")
            row=Scheduler(scenario(2),db,model,17).run(5)
            db.db.close()
            print(label,[x["answer"] for x in row["calls"]],"->",row["choice"])
            rows.append(row)
    return rows


if __name__=="__main__":
    with Model() as model:
        rows=demonstrate(model)
    (ROOT/"memory_repeat.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")

