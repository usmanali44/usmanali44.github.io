"""Run the same agents from a Python terminal, without the web interface."""
import argparse
import json
from pathlib import Path
from agents import AGENT_INFO, LearningAgent
from scenarios import preset, validate
from simulation import compare, train, csv_results

def main():
    parser=argparse.ArgumentParser(description="Compare seven Python delivery agents")
    parser.add_argument("--scenario",choices=["normal","traffic","storm","all"],default="all")
    parser.add_argument("--custom",type=Path,help="Load a custom scenario JSON file")
    parser.add_argument("--train",type=int,default=0,help="Exploration rounds before comparing")
    parser.add_argument("--traces",action="store_true",help="Show each agent's reasoning")
    parser.add_argument("--export",type=Path,help="Write CSV for a single chosen scenario")
    args=parser.parse_args()
    if not 0<=args.train<=100:parser.error("--train must be between 0 and 100")
    cases=[validate(json.loads(args.custom.read_text(encoding="utf-8")))] if args.custom else [preset(name) for name in (["normal","traffic","storm"] if args.scenario=="all" else [args.scenario])]
    if args.export and len(cases)!=1:parser.error("Choose a single scenario when using --export")
    names={key:name for key,name,_ in AGENT_INFO}
    for scenario in cases:
        learner=LearningAgent()
        if args.train:train(learner,scenario,args.train)
        results=compare(scenario,learner)
        print(f"\n{scenario['name']} | deadline {scenario['deadline']:g} min")
        print(f"{'Agent':23} {'Route':6} {'ETA':8} {'Actual':8} {'Cost':8} Result")
        for r in results:
            values=[f"{r[key]:g}" if r[key] is not None else "-" for key in ("predicted","actual","cost")]
            status="Blocked" if r["status"]=="blocked" else "On time" if r["on_time"] else "Late"
            print(f"{names[r['agent']]:23} {r['route'] or '-':6} {values[0]:8} {values[1]:8} {values[2]:8} {status}")
            if args.traces:
                for line in r["trace"]:print("  "+line)
        if args.export:args.export.write_text(csv_results(scenario,results),encoding="utf-8")

if __name__=="__main__":main()
