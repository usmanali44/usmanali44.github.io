# Dispatch Lab Python

Seven independent food-delivery agents, a Python web interface, and a Word report.

## Start

Use Python 3.11 or later. In this folder, run:

```text
python -m pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:8501. Stop with Ctrl+C. Internet is needed for the first package installation; the application itself uses local simulation data.

Every project code file is Python. Streamlit provides its own browser rendering, so this project contains no handwritten JavaScript, HTML, or CSS. The interface and agent decisions are defined in Python.

## Run from the terminal

```text
python main.py
python main.py --scenario storm --traces
python main.py --scenario storm --train 3 --traces
python main.py --scenario traffic --export traffic-results.csv
```

The terminal program and web interface call the same agent classes. The core agents, simulator, and terminal version use only the Python standard library.

## Use the web interface

- Choose a normal, traffic, or urgent rainy scenario.
- Change the weather, deadline, pickup time, urgency, and peak hour.
- Expand the route editor to change road properties or add up to eight routes.
- Inspect a chosen agent's decision trace and route calculations.
- Train the Learning Agent. In the urgent rainy preset, three rounds reveal the delay on B and change its choice to C.
- Test the Model-Based Agent with a missing traffic observation.
- Advance the Hierarchical Agent through five tasks.
- Download current results as CSV or JSON, or open the architecture tab to download diagrams.

Learning history stays in the current browser session. A reload clears it. Switching scenarios retains compatible history; edits to travel conditions create a different history key. Hierarchical progress resets when delivery conditions change.

## Project files

| File | Purpose |
| --- | --- |
| agents.py | Seven agent classes |
| scenarios.py | Preset inputs and input checks |
| environment.py | Public estimates and delivery outcomes |
| simulation.py | Agent comparison, learning feedback, exports |
| app.py | Streamlit web interface |
| run.py | Start the web application with the green theme |
| main.py | Terminal demonstration |
| visuals.py | Python drawings for diagrams and route images |
| build_report.py | Word report and recorded-result generator |
| tests/ | Agent and interface tests |
| report/Dispatch-Lab-Python-Report.docx | Editable report |
| diagrams/ | Seven architecture diagrams and banner |
| results/ | Required test evidence |

## Tests and report generation

```text
python -m unittest discover -s tests -v
python build_report.py
```

Generating the report restores its title-page placeholders. Fill in group names, complete roll numbers, section, and instructor after generation.

## Simulation assumptions

Public estimate = pickup + base travel + traffic delay + applicable rain delay. Light/moderate/heavy traffic adds 0/4/18 minutes. Synthetic hidden delays for A/B/C are 1/2/0 in clear weather and 3/8/1 in rain. A peak-hour delay is added when enabled. Training variation repeats -1/0/+1; comparisons use 0.

Outcome evaluation happens after route selection. Agents do not inspect future outcomes. Learning uses completed-trip feedback. Rain exposure is an example measure of disruption, not a real safety rating. Urgency changes the Contextual Agent's policy; it does not silently change the deadline.

The assignment lists seven architectures despite some references to six. All seven are implemented. The baseline has 21 runs; trained Learning Agent results are reported separately.

## Submission

The submission ZIP contains this Python project, the editable Word report, diagrams, results, and tests. Complete the title-page fields before submitting the report.
