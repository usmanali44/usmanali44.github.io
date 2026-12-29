import unittest
import json
from copy import deepcopy
from unittest.mock import patch
from agents import (LearningAgent, ModelBasedReflexAgent, HierarchicalAgent,
                    SimpleReflexAgent, GoalBasedAgent, UtilityBasedAgent, ContextualAgent)
from environment import estimated_time, actual_time
from scenarios import preset, validate
from simulation import compare, run_agent, train, memory_demo, csv_results, json_results

class AgentTests(unittest.TestCase):
    def test_all_21_runs_and_input_immutability(self):
        for name in ("normal","traffic","storm"):
            s=preset(name);before=deepcopy(s);results=compare(s)
            self.assertEqual(len(results),7)
            self.assertEqual(len({r["agent"] for r in results}),7)
            self.assertEqual(s,before)
            self.assertEqual(results,compare(s))
            for r in results:self.assertEqual(r["on_time"],r["actual"]<=s["deadline"])

    def test_expected_baseline_choices(self):
        expected={"normal":["A"]*7,"traffic":["B","B","A","B","B","B","A"],
                  "storm":["B","B","B","C","B","B","C"]}
        for name,routes in expected.items():
            self.assertEqual([r["route"] for r in compare(preset(name))],routes)

    def test_same_route_has_same_outcome(self):
        for name in ("normal","traffic","storm"):
            seen={}
            for r in compare(preset(name)):
                if r["route"] in seen:self.assertEqual(r["actual"],seen[r["route"]])
                seen[r["route"]]=r["actual"]

    def test_reflex_rule_uses_traffic(self):
        s=preset("normal");a=SimpleReflexAgent()
        self.assertEqual(a.decide(s)["route"]["id"],"A")
        s["routes"][0]["traffic"]="heavy"
        self.assertEqual(a.decide(s)["route"]["id"],"B")
        s.update(weather="rain",deadline=1)
        self.assertEqual(a.decide(s)["route"]["id"],"B")

    def test_model_retains_missing_and_none_values(self):
        s=preset("normal");a=ModelBasedReflexAgent()
        a.observe(dict(routes=s["routes"],order_status="picked_up"))
        a.observe(dict(routes=[dict(id="A",traffic="heavy")]))
        result=a.decide(s,dict(routes=[dict(id="A",traffic=None)]))
        self.assertEqual(result["route"]["id"],"B")
        self.assertEqual(result["state"]["routes"]["A"]["traffic"],"heavy")

    def test_model_respects_order_status(self):
        s=preset("normal");a=ModelBasedReflexAgent()
        self.assertEqual(a.decide(s,dict(routes=s["routes"]))["action"],"pickup")
        self.assertEqual(a.decide(s,dict(order_status="delivered"))["action"],"confirm")

    def test_goal_accepts_first_feasible_plan(self):
        s=preset("traffic");result=GoalBasedAgent().decide(s)
        self.assertTrue(result["feasible"])
        self.assertEqual(result["route"]["id"],"A")

    def test_goal_can_miss_due_to_prediction_error(self):
        r=run_agent("goal",preset("storm"))
        self.assertTrue(r["detail"]["feasible"])
        self.assertFalse(r["on_time"])

    def test_impossible_deadline(self):
        s=preset("storm");s["deadline"]=1
        self.assertFalse(GoalBasedAgent().decide(s)["feasible"])
        self.assertTrue(all(not r["on_time"] for r in compare(s)))

    def test_utility_cost_tradeoff(self):
        s=preset("normal");s["routes"]=s["routes"][:2]
        s["routes"][1].update(distance=4,base_time=12,cost=10)
        self.assertEqual(UtilityBasedAgent().decide(s)["route"]["id"],"B")
        s["routes"][0]["cost"]=0;s["routes"][1]["cost"]=100
        self.assertEqual(UtilityBasedAgent().decide(s)["route"]["id"],"A")

    def test_zero_costs_do_not_divide_by_zero(self):
        s=preset("normal")
        for r in s["routes"]:r["cost"]=0
        self.assertEqual(len(compare(s)),7)

    def test_learning_improves_storm_decision(self):
        s=preset("storm");learner=LearningAgent()
        self.assertEqual(run_agent("learning",s,learner)["route"],"B")
        records=train(learner,s,3)
        self.assertEqual(len(records),9)
        after=run_agent("learning",s,learner)
        self.assertEqual(after["route"],"C")
        self.assertEqual(after["predicted"],34)
        self.assertEqual(after["actual"],34)
        self.assertTrue(after["on_time"])

    def test_learning_running_mean_and_other_route(self):
        s=preset("normal");a=LearningAgent();r=s["routes"][0]
        a.record(r,s,27);a.record(r,s,21)
        self.assertEqual(a.prediction(r,s)["eta"],24)
        self.assertEqual(a.prediction(s["routes"][1],s)["count"],0)

    def test_learning_isolates_changed_context(self):
        s=preset("storm");a=LearningAgent();train(a,s,3)
        s["weather"]="clear"
        self.assertEqual(a.prediction(s["routes"][1],s)["count"],0)
        s["weather"]="rain";s["routes"][1]["base_time"]=30
        self.assertEqual(a.prediction(s["routes"][1],s)["count"],0)

    def test_bad_feedback_and_training_rounds(self):
        s=preset("normal");a=LearningAgent()
        for bad in (float("nan"),float("inf"),-1,True,"20"):
            with self.assertRaises(ValueError):a.record(s["routes"][0],s,bad)
        for bad in (0,101,True,1.5):
            with self.assertRaises(ValueError):train(a,s,bad)

    def test_hierarchy_order_and_terminal_state(self):
        h=HierarchicalAgent(preset("normal"))
        self.assertEqual([h.step()["status"] for _ in range(5)],
                         ["accepted","routed","picked_up","delivered","complete"])
        self.assertIsNone(h.step());self.assertEqual(len(h.log),5)

    def test_context_weather_urgency_and_peak(self):
        s=preset("storm");a=ContextualAgent()
        self.assertEqual(a.decide(s)["route"]["id"],"C")
        s.update(weather="clear",urgent=False)
        self.assertEqual(a.decide(s)["route"]["id"],"A")
        s["urgent"]=True;s["peak_hour"]=True
        self.assertEqual(a.decide(s)["predicted"],28)

    def test_one_open_route_and_all_closed(self):
        s=preset("normal")
        for r in s["routes"][:2]:r["closed"]=True
        self.assertEqual([r["route"] for r in compare(s)],["C"]*7)
        s["routes"][2]["closed"]=True
        for r in compare(s):
            self.assertEqual(r["status"],"blocked");self.assertIsNone(r["actual"])
        h=HierarchicalAgent(s);h.decide();self.assertEqual(len(h.log),2)

    def test_all_roads_heavy_and_rain_no_protected_road(self):
        s=preset("storm")
        for r in s["routes"]:r.update(traffic="heavy",exposure=.8)
        self.assertEqual(run_agent("reflex",s)["route"],"A")
        self.assertIsNotNone(run_agent("contextual",s)["route"])

    def test_additional_routes_and_short_deadlines(self):
        s=preset("storm");s["routes"].append(dict(s["routes"][2],id="D",base_time=5,cost=50))
        self.assertEqual(run_agent("learning",s)["route"],"D")
        self.assertEqual(len(compare(s)),7)

    def test_numeric_and_duplicate_input_validation(self):
        for bad in (float("nan"),True,-1,301):
            s=preset("normal");s["deadline"]=bad
            with self.assertRaises(ValueError):validate(s)
        s=preset("normal");s["routes"][1]["id"]="A"
        with self.assertRaises(ValueError):validate(s)

    def test_outcomes_are_not_used_during_decisions(self):
        s=preset("storm")
        with patch("environment.actual_time",side_effect=AssertionError("Future outcome leaked")):
            for a in [SimpleReflexAgent(),ModelBasedReflexAgent(),GoalBasedAgent(),UtilityBasedAgent(),LearningAgent(),HierarchicalAgent(s),ContextualAgent()]:
                self.assertIsNotNone(a.decide(s)["route"])

    def test_repeatable_variation_and_memory_demo(self):
        s=preset("normal");r=s["routes"][0]
        self.assertEqual(actual_time(r,s,0)+1,actual_time(r,s,1))
        demo=memory_demo(s)
        self.assertNotIn("traffic",demo["observation"][0])
        self.assertEqual(demo["after"]["routes"]["A"]["traffic"],"heavy")
        self.assertEqual(demo["selected"],"B")

    def test_exports_include_seven_results(self):
        s=preset("normal");results=compare(s)
        self.assertEqual(len(json.loads(json_results(s,results))["results"]),7)
        self.assertEqual(len(csv_results(s,results).splitlines()),8)

if __name__=="__main__":unittest.main()
