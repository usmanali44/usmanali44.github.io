"""CampusFlow: three communicating agents and a single-slot booking simulation."""
import math, re, time, json, sqlite3
from collections import Counter
from copy import deepcopy
from pathlib import Path

METHODS = ["Input–Output", "CoT", "Few-Shot CoT", "CoT + Self-Consistency",
           "Tree of Thought", "ReAct", "ReAct + Reflection"]
ROOMS = [
    dict(id="A", name="Lab 1", seats=40, pcs=30, open=True),
    dict(id="B", name="Lab 2", seats=45, pcs=40, open=True),
    dict(id="C", name="Lab 3", seats=50, pcs=48, open=False),
    dict(id="D", name="Hall 101", seats=60, pcs=0, open=True),
    dict(id="E", name="Lab 4", seats=55, pcs=52, open=True)]
CASES = [
    ("Lecture seating", 46, False, "", ""),
    ("Five missing PCs", 35, True, "", ""),
    ("Capacity pressure", 50, True, "", ""),
    ("Sudden closure", 35, True, "", "B"),
    ("No feasible lab", 53, True, "", ""),
    ("Booking conflict", 38, True, "BE", "")]


def scenario(i):
    title, size, lab, busy, close = CASES[i]
    rooms = deepcopy(ROOMS)
    for r in rooms:
        if r["id"] in busy:
            r["open"] = False
    return dict(title=title, size=size, lab=lab, close=close, rooms=rooms)


def validate(d):
    if type(d.get("size")) is not int or not 1 <= d["size"] <= 120:
        raise ValueError("Choose a class of 1 to 120 students.")
    if type(d.get("lab")) is not bool or d.get("close") not in list("ABCDE")+[""]:
        raise ValueError("Invalid request.")
    if len(d["rooms"]) != len(ROOMS):
        raise ValueError("Expected five rooms.")
    rooms = deepcopy(ROOMS)
    for r, src in zip(rooms, d["rooms"]):
        if type(src["open"]) is not bool or type(src["pcs"]) is not int or not 0 <= src["pcs"] <= r["seats"]:
            raise ValueError("Check computer counts and availability.")
        r.update(open=src["open"], pcs=src["pcs"])
    return dict(title=next((s[0] for s in CASES if d.get("title")==s[0]), "Custom request"),
                size=d["size"], lab=d["lab"], close=d["close"], rooms=rooms)


# Small SQLite vector index. Sparse word counts, normalized at query time.
POLICIES = {
    "lab computer working PC": "Lab policy: each student needs a seat and a working PC.",
    "lecture seating hall": "Lecture policy: each student needs a seat. PCs are optional.",
    "allocation availability capacity": "Only free rooms qualify. Choose fewest spare seats, then earliest ID."}


def vector(text):
    return Counter(re.findall("[a-z]+", text.lower()))


def cosine(a, b):
    dot = sum(v*b.get(k, 0) for k,v in a.items())
    return dot / max(1, math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values())))


class Memory:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS policy (text TEXT PRIMARY KEY, vec TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS episodes (record TEXT)")
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO policy VALUES (?,?)",
                [(v, json.dumps(vector(k))) for k,v in POLICIES.items()])

    def retrieve(self, lab):
        q = vector("allocation availability " + ("lab computer PC" if lab else "lecture seating"))
        ranked = sorted([(cosine(q, json.loads(v)), t) for t,v in self.db.execute("SELECT * FROM policy")],
                        reverse=True)
        return " ".join(t for score,t in ranked[:2] if score > 0)

    def recent(self):
        return [json.loads(x[0]) for x in self.db.execute("SELECT record FROM episodes ORDER BY rowid DESC LIMIT 12")]

    def save(self, episode):
        with self.db:
            self.db.execute("INSERT INTO episodes VALUES (?)", (json.dumps(episode),))

    def clear(self):
        with self.db:
            self.db.execute("DELETE FROM episodes")


class Board:
    """Shared state plus addressed messages. The event list is an audit trail."""
    def __init__(self, request):
        self.rooms = {r["id"]:deepcopy(r) for r in request["rooms"]}
        self.rejected = {}
        self.events = []
        self.reserved = None

    def send(self, sender, receiver, text, kind="Message", room=""):
        self.events.append(dict(sender=sender, to=receiver, text=text, kind=kind, room=room,
                                excluded=list(self.rejected)))


class Resource:
    def __init__(self, board, req):
        self.b, self.req = board, req
        self.pending = req["close"]

    def observe(self):
        free = [k for k,r in self.b.rooms.items() if r["open"]]
        self.b.send("Resource","Board","11:00 snapshot · Free rooms: " + (", ".join(free) or "none") +
                    ". Inventory published to shared state.", "Observe")

    def change(self):
        # An external event happens after planning, before any first booking.
        if self.pending:
            k = self.pending
            self.b.rooms[k]["open"] = False
            self.pending = ""
            self.b.send("Resource","All",f"Closure alert · {k} just closed. Availability updated.", "Change", k)

    def inspect(self, k):
        r = self.b.rooms[k]
        status = "free" if r["open"] else "unavailable"
        self.b.send("Resource","Evaluator",f'{k} is {status} · {r["seats"]} seats · {r["pcs"]} working PCs.',"Observe",k)
        return r

    def commit(self, k):
        if k == "N":
            return
        if not self.b.rooms[k]["open"] or self.b.reserved:
            raise RuntimeError("Booking conflict")
        self.b.reserved = k
        self.b.rooms[k]["open"] = False
        self.b.send("Resource","Board",f"{k} reserved for 11:00. The shared calendar now shows it as occupied.", "Book",k)


class Evaluator:
    def __init__(self, board, req):
        self.b, self.req = board, req

    def problems(self, k):
        r = self.b.rooms[k]
        n = self.req["size"]
        issues = []
        if not r["open"]:
            issues.append("unavailable")
        if n > r["seats"]:
            issues.append(f'{n-r["seats"]} seats short')
        if self.req["lab"] and n > r["pcs"]:
            issues.append(f'{n-r["pcs"]} PCs short')
        return issues

    def ranking(self):
        return sorted((k for k in self.b.rooms if not self.problems(k)),
                      key=lambda k:(self.b.rooms[k]["seats"]-self.req["size"], k))

    def review(self, k):
        if k=="N":
            reasons = ["a suitable room exists"] if self.ranking() else []
        else:
            reasons = self.problems(k)
        if reasons:
            self.b.rejected[k] = reasons
            self.b.send("Evaluator","Scheduler", f"Reject {k} · "+", ".join(reasons)+". Store for this run.", "Reject", k)
        else:
            self.b.send("Evaluator","Scheduler",f"{k} passes all hard constraints.", "Accept", k)
        return not reasons


EXAMPLES = """Worked example 1: lab of 20. X free 22 seats 18 PCs, Y free 30 seats 25 PCs.
Check: X lacks 2 PCs. Y passes. Choose Y.
Worked example 2: lecture of 31. X free 35 seats 0 PCs, Y free 50 seats 40 PCs.
Both pass. X wastes 4 seats vs 19. Choose X.
Worked example 3: lab of 60, only X free with 30 PCs. No feasible option. Choose N.
"""


class Scheduler:
    def __init__(self, req, memory, model, seed):
        self.req, self.memory, self.model, self.seed = req, memory, model, seed
        self.b = Board(req)
        self.resource = Resource(self.b,req)
        self.evaluator = Evaluator(self.b,req)
        self.calls = []
        self.rules = memory.retrieve(req["lab"])

    def send(self, text, kind="Plan", k="", to="Board"):
        self.b.send("Scheduler",to,text,kind,k)

    def ask(self, prompt, options):
        response = self.model.select(prompt, list(options), self.seed+len(self.calls)*101)
        self.calls.append(response)
        return response["answer"]

    def context(self):
        task = "lab" if self.req["lab"] else "lecture"
        rows = [f'{k} {"free" if r["open"] else "busy"} {r["seats"]} seats {r["pcs"]} PCs'
                for k,r in self.b.rooms.items()]
        return f'{self.rules}\nRequest: {task} for {self.req["size"]} students. N means none feasible.\n'+"\n".join(rows)

    def structured(self, few=False):
        # Executable decomposition supplies auditable summaries, never hidden model reasoning.
        n = self.req["size"]
        checks = []
        for k,r in self.b.rooms.items():
            reasons = self.evaluator.problems(k)
            checks.append(k+" "+(", ".join(reasons) if reasons else f'PASS, {r["seats"]-n} spare'))
        self.send("1 · Require "+str(n)+" seats"+(" and working PCs." if self.req["lab"] else "."),
                  "Check")
        self.send("2 · Availability and capacity checks: "+" / ".join(checks),"Check")
        prompt = (EXAMPLES if few else "") + self.context() + "\nStep 1: match the class type. Step 2: inspect checks.\n" + "\n".join(checks) + "\nStep 3: choose PASS with least spare seats, or N if no PASS."
        k = self.ask(prompt, "ABCDEN")
        self.send("3 · Model selection after checks: "+k, "Decision", k)
        return k

    def tree(self):
        # One branch per room: inspect feasibility, then simulate its booking cost.
        branches = []
        remaining = list(self.b.rooms)
        for _ in range(len(remaining)):
            k = self.ask(self.context()+"\nWhich remaining branch should be explored next?", remaining)
            remaining.remove(k)
            issues = self.evaluator.problems(k)
            if issues:
                self.send(k+" → prune · "+", ".join(issues), "Branch",k)
            else:
                cost = self.b.rooms[k]["seats"] - self.req["size"]
                branches.append((cost,k))
                self.send(f"{k} → simulate booking → {cost} spare seats.", "Branch",k)
        return min(branches)[1] if branches else "N"

    def once(self, method):
        if method == 0:
            return self.ask(self.context()+"\nSelect the best room or N.", "ABCDEN")
        if method in (1,2):
            return self.structured(few=method==2)
        if method == 3:
            votes = Counter(self.structured() for _ in range(5))
            # Strict majority wins. Break plurality ties by feasibility, then size.
            ranked = self.evaluator.ranking()+["N"]
            result = min(votes,key=lambda x:(-votes[x], ranked.index(x) if x in ranked else 99,x))
            self.send(f"Five independent attempts · {dict(votes)} → {result}.", "Vote",result)
            return result
        return self.tree()

    def react(self, reflect):
        # Episodic evidence changes inspection order only. Recheck stale information.
        history = next((e for e in self.memory.recent() if e["lab"]==self.req["lab"] and e["flags"]),None)
        if history:
            for k in history["flags"]:
                if k in self.b.rooms:
                    self.send("Prior episode flagged "+k+". Verify before proposing it.", "Recall", k,"Resource")
                    self.resource.inspect(k)
                    self.evaluator.review(k)
        # At most one try per room. Every failed action removes one candidate.
        for turn in range(1,6):
            options = [k for k,r in self.b.rooms.items() if r["open"] and k not in self.b.rejected]
            if not options:
                break
            k = self.ask(self.context()+"\nAlready rejected: "+str(self.b.rejected)+
                         "\nSelect the most promising room to inspect next.",options)
            self.send(f"Cycle {turn} · Propose {k} and request a live check.", "Act",k,"Resource")
            self.resource.change()
            self.resource.inspect(k)
            ok = self.evaluator.review(k)
            if reflect:
                ranked = self.evaluator.ranking()
                if not ok or (ranked and k != ranked[0]):
                    issue = ", ".join(self.b.rejected[k]) if not ok else "avoidable unused seating"
                    self.send(f"Problem with draft {k}: {issue}. Recheck every open room and minimize unused seats.",
                              "Reflect",k,"Evaluator")
                    if not ranked:
                        self.send("No alternative passed the second check.", "Revise")
                        return "N"
                    best = ranked[0]
                    self.send(f"Revise {k} → {best}. Best verified fit has {self.b.rooms[best]['seats']-self.req['size']} spare seats.",
                              "Revise",best,"Resource")
                    self.resource.inspect(best)
                    if self.evaluator.review(best):
                        return best
                    continue
                self.send(f"Audit of {k} found no lower-cost feasible choice.", "Reflect",k)
            if ok:
                return k
            self.send("Next cycle excludes "+", ".join(self.b.rejected)+".", "Adapt")
        return "N"

    def run(self, method):
        start = time.perf_counter()
        self.resource.observe()
        self.send(self.rules,"Retrieve")
        if method < 5:
            k = self.once(method)
            self.send(f"Submit {k} for final validation.", "Act", k, "Resource")
            self.resource.change()
            if k!="N":
                self.resource.inspect(k)
            valid = self.evaluator.review(k)
        else:
            k = self.react(method==6)
            valid = self.evaluator.review(k) if k=="N" else True
        if valid:
            self.resource.commit(k)
        result = ("No feasible room" if k=="N" else self.b.rooms[k]["name"]+" reserved") if valid else "Proposal blocked"
        self.send(result+" · End of run.", "Stop",k)
        ep = dict(size=self.req["size"],lab=self.req["lab"], method=METHODS[method], result=result,
                  flags={x:y for x,y in self.b.rejected.items() if x!="N"}, choice=k)
        self.memory.save(ep)
        self.send("Episode saved with "+str(len(ep["flags"]))+" room warning(s).", "Save")
        seconds = time.perf_counter()-start
        return dict(request=self.req,method=METHODS[method],choice=k,valid=valid,result=result,
                    seconds=round(seconds,4),seed=self.seed,events=self.b.events,episode=ep,
                    steps=len(self.b.events),calls=self.calls,tokens=sum(c["tokens"] for c in self.calls))

