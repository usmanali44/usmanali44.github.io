"""Public estimates and a separate synthetic delivery environment."""
from scenarios import TRAFFIC_DELAY

def open_routes(scenario):
    return [route for route in scenario["routes"] if not route["closed"]]

def estimated_time(route, scenario):
    """Information available before delivery. All times count from order acceptance."""
    rain = route["rain_delay"] if scenario["weather"] == "rain" else 0
    return round(scenario["pickup_time"] + route["base_time"]
                 + TRAFFIC_DELAY[route["traffic"]] + rain, 2)

def actual_time(route, scenario, episode=1):
    """Evaluate a selected route AFTER deciding, never while choosing it.

    Residuals are artificial teaching assumptions. Variation repeats -1, 0, +1.
    All comparison runs use episode 1, so identical routes have equal outcomes.
    """
    residuals = {"A": 3, "B": 8, "C": 1} if scenario["weather"] == "rain" else {"A": 1, "B": 2, "C": 0}
    residual = residuals.get(route["id"], 2 if scenario["weather"] == "rain" else 1)
    peak = route["peak_delay"] if scenario["peak_hour"] else 0
    variation = (-1, 0, 1)[episode % 3]
    return round(max(scenario["pickup_time"], estimated_time(route, scenario)
                     + residual + peak + variation), 2)
