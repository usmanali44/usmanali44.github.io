"""Run decisions, then evaluate them using the shared delivery environment."""
from copy import deepcopy
import csv
import io
import json
from agents import AGENT_CLASSES, AGENT_INFO, ModelBasedReflexAgent
from environment import actual_time, estimated_time, open_routes
from scenarios import validate

def run_agent(agent_id, scenario, learner=None):
    validate(scenario)
    s = deepcopy(scenario)
    if agent_id not in AGENT_CLASSES:
        raise ValueError("Unknown agent")
    if agent_id == "hierarchical":
        agent = AGENT_CLASSES[agent_id](s)
    elif agent_id == "learning" and learner is not None:
        agent = learner
    else:
        agent = AGENT_CLASSES[agent_id]()
    decision = agent.decide(s)
    route = decision["route"]
    result = dict(agent=agent_id, route=route["id"] if route else None, predicted=None,
                  actual=None, cost=None, distance=None, on_time=False,
                  status="blocked", trace=list(decision["trace"]), detail=decision)
    if route is None:
        result["trace"].append("Delivery is blocked because no route is open.")
        return result
    predicted = decision.get("predicted")
    if predicted is None:
        predicted = estimated_time(route, s)
    actual = actual_time(route, s, episode=1)
    result.update(predicted=predicted, actual=actual, cost=route["cost"],
                  distance=route["distance"], on_time=actual <= s["deadline"], status="delivered")
    result["trace"].append(f"Simulated delivery: {actual:g} min; deadline {s['deadline']:g} min; {'on time' if result['on_time'] else 'late'}.")
    return result

def compare(scenario, learner=None):
    return [run_agent(agent_id, scenario, learner) for agent_id, _, _ in AGENT_INFO]

def train(learner, scenario, rounds=3):
    validate(scenario)
    if isinstance(rounds, bool) or not isinstance(rounds, int) or not 1 <= rounds <= 100:
        raise ValueError("Training rounds must be between 1 and 100")
    records = []
    for _ in range(rounds):
        for route in open_routes(scenario):
            before = learner.prediction(route, scenario)
            actual = actual_time(route, scenario, episode=before["count"])
            learner.record(route, scenario, actual)
            records.append(dict(route=route["id"], public_eta=estimated_time(route, scenario),
                                actual=actual, after=learner.prediction(route, scenario)))
    return records

def memory_demo(scenario):
    """Two observations: read congestion, then omit that reading."""
    s = deepcopy(scenario)
    s["routes"][0]["traffic"] = "heavy"
    agent = ModelBasedReflexAgent()
    agent.observe(dict(routes=s["routes"], weather=s["weather"], order_status="picked_up"))
    before = deepcopy(agent.state)
    partial = deepcopy(s["routes"])
    del partial[0]["traffic"]
    decision = agent.decide(s, dict(routes=partial))
    return dict(before=before, observation=partial, after=deepcopy(agent.state),
                selected=decision["route"]["id"] if decision["route"] else None, trace=decision["trace"])

def csv_results(scenario, results):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Scenario", "Agent", "Route", "Predicted min", "Simulated min", "Cost Rs", "Deadline min", "On time", "Trace"])
    names = {key: name for key, name, _ in AGENT_INFO}
    for r in results:
        writer.writerow([scenario.get("name", "Custom"), names[r["agent"]], r["route"], r["predicted"],
                         r["actual"], r["cost"], scenario["deadline"], r["on_time"], " | ".join(r["trace"])])
    return output.getvalue()

def json_results(scenario, results):
    return json.dumps(dict(scenario=scenario, evaluation_episode=1, results=results), indent=2)
