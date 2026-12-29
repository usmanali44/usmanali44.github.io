"""Shared delivery inputs and the three required scenarios."""
from copy import deepcopy
from math import isfinite

TRAFFIC_DELAY = {"light": 0, "moderate": 4, "heavy": 18}
PRESET_NAMES = {
    "normal": "A clear run",
    "traffic": "The traffic detour",
    "storm": "Against the clock",
}

def preset(name):
    """Return a fresh scenario so one experiment cannot change another."""
    if name not in PRESET_NAMES:
        raise ValueError("Unknown scenario name")
    routes = [
        dict(id="A", name="Market Street", distance=4.0, base_time=12.0,
             cost=80.0, traffic="light", rain_delay=9.0, exposure=0.9,
             peak_delay=6.0, closed=False),
        dict(id="B", name="Canal Road", distance=6.0, base_time=16.0,
             cost=110.0, traffic="light", rain_delay=6.0, exposure=0.6,
             peak_delay=3.0, closed=False),
        dict(id="C", name="Ring Road", distance=8.0, base_time=26.0,
             cost=95.0, traffic="light", rain_delay=2.0, exposure=0.15,
             peak_delay=1.0, closed=False),
    ]
    scenario = dict(id=name, name=PRESET_NAMES[name], routes=routes,
                    weather="clear", urgent=False, peak_hour=False,
                    deadline=45.0, pickup_time=5.0)
    if name in ("traffic", "storm"):
        routes[0]["traffic"] = "heavy"
        routes[1]["traffic"] = "moderate"
        scenario["deadline"] = 40.0
    if name == "storm":
        scenario.update(weather="rain", urgent=True, deadline=35.0)
    return scenario

def _number(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number")
    if not isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label} must be between {low} and {high}")

def validate(scenario):
    """Reject bad inputs before any agent runs."""
    if scenario.get("weather") not in ("clear", "rain"):
        raise ValueError("Weather must be clear or rain")
    _number(scenario.get("deadline"), "Deadline", 1, 300)
    _number(scenario.get("pickup_time"), "Pickup time", 0, 60)
    for key in ("urgent", "peak_hour"):
        if not isinstance(scenario.get(key), bool):
            raise ValueError(f"{key} must be true or false")
    routes = scenario.get("routes")
    if not isinstance(routes, list) or not 1 <= len(routes) <= 8:
        raise ValueError("Provide between one and eight routes")
    seen = set()
    limits = {"distance": (.1, 100), "base_time": (1, 180), "cost": (0, 10000),
              "rain_delay": (0, 120), "exposure": (0, 1), "peak_delay": (0, 120)}
    for route in routes:
        route_id = route.get("id")
        if not isinstance(route_id, str) or not route_id.strip() or route_id in seen:
            raise ValueError("Each route needs a unique non-empty ID")
        seen.add(route_id)
        if route.get("traffic") not in TRAFFIC_DELAY:
            raise ValueError(f"Route {route_id}: invalid traffic")
        if not isinstance(route.get("closed"), bool):
            raise ValueError(f"Route {route_id}: closed must be true or false")
        for key, (low, high) in limits.items():
            _number(route.get(key), f"Route {route_id} {key}", low, high)
    return scenario

def copy_scenario(scenario):
    return deepcopy(scenario)
