"""No inference needed. Replay the actual calls and verify all recorded outcomes."""
import json, unittest
from agents import Memory, Scheduler, scenario, validate
from benchmark import reference, summarize
from local_model import ROOT
from agents import METHODS


class Samples:
    def __init__(self,rows):
        self.rows=iter(rows)

    def select(self,prompt,options,seed):
        sample=next(self.rows)
        assert (prompt,options,seed)==(sample["prompt"],sample["allowed"],sample["seed"])
        assert sample["answer"] in options
        return sample


class SystemTests(unittest.TestCase):
    def setUp(self):
        self.mem=Memory()
        self.addCleanup(self.mem.db.close)

    def test_reference(self):
        self.assertEqual([reference(scenario(i)) for i in range(6)],list("EBEENN"))

    def test_validation(self):
        req=scenario(0)
        req["rooms"][0]["pcs"]=41
        with self.assertRaises(ValueError):
            validate(req)

    def test_rag(self):
        self.assertIn("PCs are optional",self.mem.retrieve(False))
        self.assertNotIn("optional",self.mem.retrieve(True))

    def test_empty_campus(self):
        req=scenario(0)
        for room in req["rooms"]:
            room["open"]=False
        result=Scheduler(req,self.mem,Samples([]),17).run(5)
        self.assertEqual(result["choice"],"N")
        self.assertTrue(result["valid"])

    def test_all_recorded_trials(self):
        data=ROOT/"evidence"
        rows=[json.loads(line) for line in (data/"traces.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(rows),126)
        self.assertEqual(len(set((x["method"],x["seed"],x["case"]) for x in rows)),126)
        for r in rows:
            self.mem.clear()
            req=validate(scenario(r["case"]))
            self.assertEqual(req,r["request"])
            run=Scheduler(req,self.mem,Samples(r["calls"]),r["seed"]).run(METHODS.index(r["method"]))
            for key in ("choice","valid","episode","steps","tokens","result"):
                self.assertEqual(run[key],r[key])
            self.assertEqual([e["kind"] for e in r["events"]],[e["kind"] for e in run["events"]])
            self.assertEqual(reference(req),r["target"])
            self.assertEqual(r["correct"],r["valid"] and r["choice"]==reference(req))
            bookings=[e["room"] for e in run["events"] if e["kind"]=="Book"]
            self.assertEqual(bookings,[r["choice"]] if r["valid"] and r["choice"]!="N" else [])
            if r["method"]=="ReAct":
                ids=[c["answer"] for c in run["calls"]]
                self.assertEqual(len(ids),len(set(ids)))
                self.assertLessEqual(len(ids),5)
            if r["method"]=="CoT + Self-Consistency":
                self.assertEqual(len(run["calls"]),5)
        self.assertEqual(summarize(rows),json.loads((data/"summary.json").read_text(encoding="utf8")))

    def test_episodic_experience(self):
        rows=json.loads((ROOT/"evidence"/"memory_repeat.json").read_text(encoding="utf8"))
        for r in rows:
            out=Scheduler(scenario(2),self.mem,Samples(r["calls"]),17).run(5)
            self.assertEqual(out["choice"],"E")
        self.assertIn("Recall",[e["kind"] for e in out["events"]])
        self.assertLess(len(rows[1]["calls"]),len(rows[0]["calls"]))


if __name__=="__main__":
    unittest.main(verbosity=2)

