"""Seven independent Python agents for the same delivery environment.

Each decide method receives the same scenario and returns a route plus reasons.
These classes do not call actual_time while selecting a route.
"""
from copy import deepcopy
from math import isfinite
from environment import estimated_time, open_routes
from scenarios import TRAFFIC_DELAY

AGENT_INFO = [
    ("reflex", "Simple Reflex", "Uses IF-THEN rules on the current traffic observation."),
    ("model", "Model-Based Reflex", "Keeps an internal state and uses it when observations are missing."),
    ("goal", "Goal-Based", "Searches for a delivery plan that meets the deadline."),
    ("utility", "Utility-Based", "Compares time, distance, traffic, and cost using a score."),
    ("learning", "Learning", "Improves route estimates using feedback from previous trips."),
    ("hierarchical", "Hierarchical", "Breaks delivery into five ordered tasks."),
    ("contextual", "Contextual", "Uses weather, urgency, peak hour, and road exposure to adapt its choice."),
]

def distance_order(route):
    return route["distance"], route["id"]

def traffic_rule(scenario, trace):
    routes = sorted(open_routes(scenario), key=distance_order)
    if not routes:
        trace.append("No open route is available.")
        return None
    nearest = routes[0]
    trace.append(f"Nearest open route {nearest['id']} has {nearest['traffic']} traffic.")
    if nearest["traffic"] == "heavy":
        alternatives = [r for r in routes if r["traffic"] != "heavy"]
        if alternatives:
            trace.append(f"IF the nearest road is busy, THEN use the nearest non-heavy alternative: {alternatives[0]['id']}.")
            return alternatives[0]
    trace.append(f"Otherwise take the nearest open route: {nearest['id']}.")
    return nearest

class SimpleReflexAgent:
    def decide(self, scenario):
        trace = ["Apply a traffic rule to the current observation."]
        return {"route": traffic_rule(scenario, trace), "trace": trace}

class ModelBasedReflexAgent:
    def __init__(self):
        self.state = dict(routes={}, weather="clear", order_status="accepted", current_route=None)

    def observe(self, percept):
        for key in ("weather", "order_status"):
            if key in percept and percept[key] is not None:
                self.state[key] = percept[key]
        for route in percept.get("routes", []):
            remembered = self.state["routes"].setdefault(route["id"], {})
            for key, value in route.items():
                if value is not None:
                    remembered[key] = value

    def decide(self, scenario, percept=None):
        if percept is None:
            percept = dict(routes=scenario["routes"], weather=scenario["weather"], order_status="picked_up")
        self.observe(percept)
        trace = [f"Update internal state. Order status: {self.state['order_status']}.",
                 "Keep the last known value when a reading is missing."]
        if self.state["order_status"] == "delivered":
            return dict(route=None, action="confirm", trace=trace + ["Delivery is finished. Confirm it."], state=deepcopy(self.state))
        if self.state["order_status"] != "picked_up":
            return dict(route=None, action="pickup", trace=trace + ["Pick up food before dispatch."], state=deepcopy(self.state))
        remembered = deepcopy(scenario)
        remembered.update(weather=self.state["weather"], routes=list(self.state["routes"].values()))
        route = traffic_rule(remembered, trace)
        self.state["current_route"] = route["id"] if route else None
        return dict(route=route, trace=trace, state=deepcopy(self.state))

class GoalBasedAgent:
    def decide(self, scenario):
        trace = [f"Goal: deliver within {scenario['deadline']:g} minutes."]
        routes = sorted(open_routes(scenario), key=distance_order)
        for route in routes:
            eta = estimated_time(route, scenario)
            feasible = eta <= scenario["deadline"]
            trace.append(f"Plan via {route['id']}: pickup, travel, deliver, confirm. ETA {eta:g} min: {'feasible' if feasible else 'too slow'}.")
            if feasible:
                trace.append("Accept the first feasible plan in distance order.")
                return dict(route=route, trace=trace, feasible=True)
        route = min(routes, key=lambda r: (estimated_time(r, scenario), distance_order(r)), default=None)
        trace.append("No plan meets the deadline. Report an infeasible goal and use the quickest available fallback.")
        return dict(route=route, trace=trace, feasible=False)

class UtilityBasedAgent:
    def decide(self, scenario):
        routes = open_routes(scenario)
        max_time = max([1] + [estimated_time(r, scenario) for r in routes])
        max_distance = max([1] + [r["distance"] for r in routes])
        max_cost = max([1] + [r["cost"] for r in routes])
        scores = []
        for route in routes:
            penalty = (0.45 * estimated_time(route, scenario) / max_time
                       + 0.15 * route["distance"] / max_distance
                       + 0.20 * TRAFFIC_DELAY[route["traffic"]] / 18
                       + 0.20 * route["cost"] / max_cost)
            scores.append(dict(route=route["id"], score=round(100 * (1 - penalty), 2), eta=estimated_time(route, scenario)))
        scores.sort(key=lambda item: (-item["score"], item["route"]))
        trace = ["Compare utility: time 45%, distance 15%, traffic 20%, cost 20%.",
                 "Normalize time, distance, and cost by the largest value among open routes."]
        trace += [f"Route {x['route']}: utility {x['score']:g}/100, ETA {x['eta']:g} min." for x in scores]
        route = next((r for r in routes if scores and r["id"] == scores[0]["route"]), None)
        return dict(route=route, trace=trace, scores=scores)

class LearningAgent:
    def __init__(self):
        self.history = {}

    @staticmethod
    def context_key(route, scenario):
        # Costs and deadlines do not change travel-time errors.
        return (route["id"], route["distance"], route["base_time"], route["traffic"],
                route["rain_delay"], route["peak_delay"], scenario["weather"],
                scenario["peak_hour"], scenario["pickup_time"])

    def prediction(self, route, scenario):
        old = self.history.get(self.context_key(route, scenario), dict(count=0, mean_error=0))
        eta = max(scenario["pickup_time"], estimated_time(route, scenario) + old["mean_error"])
        return dict(eta=round(eta, 2), count=old["count"], correction=round(old["mean_error"], 2))

    def record(self, route, scenario, delivery_time):
        if isinstance(delivery_time, bool) or not isinstance(delivery_time, (int, float)) or not isfinite(delivery_time) or delivery_time < 0:
            raise ValueError("Feedback must be a finite non-negative delivery time")
        key = self.context_key(route, scenario)
        old = self.history.get(key, dict(count=0, mean_error=0))
        count = old["count"] + 1
        error = delivery_time - estimated_time(route, scenario)
        new_mean = old["mean_error"] + (error - old["mean_error"]) / count
        self.history[key] = dict(count=count, mean_error=new_mean)

    def decide(self, scenario):
        scores = [dict(route=r["id"], **self.prediction(r, scenario)) for r in open_routes(scenario)]
        scores.sort(key=lambda item: (item["eta"], item["route"]))
        trace = ["Use public ETA plus the mean error learned from past deliveries in this route context."]
        trace += [f"Route {x['route']}: {x['count']} trips, correction {x['correction']:+g} min, predicted {x['eta']:g} min." for x in scores]
        route = next((r for r in scenario["routes"] if scores and r["id"] == scores[0]["route"]), None)
        return dict(route=route, trace=trace, scores=scores, predicted=scores[0]["eta"] if scores else None)

class HierarchicalAgent:
    TASKS = ["Accept order", "Choose route", "Pick up food", "Deliver order", "Confirm delivery"]

    def __init__(self, scenario):
        self.scenario = deepcopy(scenario)
        self.index = 0
        self.route = None
        self.status = "new"
        self.log = []

    def step(self):
        if self.status in ("complete", "blocked"):
            return None
        task = self.TASKS[self.index]
        if self.index == 0:
            self.status = "accepted"
        elif self.index == 1:
            self.route = min(open_routes(self.scenario), key=lambda r: (estimated_time(r, self.scenario), distance_order(r)), default=None)
            if self.route is None:
                self.status = "blocked"
                item = dict(task=task, status=self.status, detail="No open route. Stop the remaining tasks.")
                self.log.append(item)
                return item
            self.status = "routed"
        elif self.index == 2:
            if self.route is None:
                raise ValueError("Choose a route before pickup")
            self.status = "picked_up"
        elif self.index == 3:
            if self.status != "picked_up":
                raise ValueError("Pick up food before delivery")
            self.status = "delivered"
        elif self.index == 4:
            if self.status != "delivered":
                raise ValueError("Deliver before confirmation")
            self.status = "complete"
        detail = f"Choose route {self.route['id']} using the smallest public ETA." if self.index == 1 else f"Task finished. Order state: {self.status}."
        item = dict(task=task, status=self.status, detail=detail)
        self.log.append(item)
        self.index += 1
        return item

    def decide(self, scenario=None):
        while self.step() is not None:
            pass
        return dict(route=self.route, trace=[f"{x['task']}: {x['detail']}" for x in self.log], tasks=deepcopy(self.log))

class ContextualAgent:
    def decide(self, scenario):
        routes = open_routes(scenario)
        trace = [f"Collect context: {scenario['weather']} weather, {'urgent' if scenario['urgent'] else 'standard'} order, {'peak' if scenario['peak_hour'] else 'off-peak'} hour."]
        if scenario["weather"] == "rain":
            protected = [r for r in routes if r["exposure"] <= 0.35]
            if protected:
                routes = protected
                trace.append("Rain rule: prefer roads with exposure at most 0.35.")
            else:
                trace.append("No low-exposure road is open. Compare all open roads.")
        scores = [dict(route=r["id"], eta=round(estimated_time(r, scenario) + (r["peak_delay"] if scenario["peak_hour"] else 0), 2), cost=r["cost"], exposure=r["exposure"]) for r in routes]
        scores.sort(key=lambda x: (x["eta"] if scenario["urgent"] else x["cost"], x["eta"], x["route"]))
        trace.append("Urgent order: choose the quickest remaining road." if scenario["urgent"] else "Standard order: choose the cheapest remaining road.")
        trace += [f"Route {x['route']}: context-adjusted ETA {x['eta']:g} min, cost Rs {x['cost']:g}." for x in scores]
        route = next((r for r in routes if scores and r["id"] == scores[0]["route"]), None)
        return dict(route=route, trace=trace, scores=scores, predicted=scores[0]["eta"] if scores else None)

AGENT_CLASSES = {"reflex": SimpleReflexAgent, "model": ModelBasedReflexAgent,
                 "goal": GoalBasedAgent, "utility": UtilityBasedAgent,
                 "learning": LearningAgent, "hierarchical": HierarchicalAgent,
                 "contextual": ContextualAgent}
