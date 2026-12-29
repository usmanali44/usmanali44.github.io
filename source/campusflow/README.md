# CampusFlow

CampusFlow is a multi-agent classroom and laboratory allocation lab for Agent-Based Modeling Assignment 3. The Scheduler uses Qwen to propose actions. The Resource agent reports inventory and changes, while the Evaluator checks feasibility and records feedback.

## Browser replay

Open [the recorded CampusFlow experiments](https://usmanali44.github.io/campusflow-replay.html) to inspect the 126 trials without installing a runtime. The `evidence` folder contains the trial CSV, traces, comparison table, and a two-run memory example.

## Live run on Windows

1. Install Python 3.12 or later and extract the source ZIP into a writable folder.
2. Download the Windows x64 CPU archive named `llama-b6092-bin-win-cpu-x64.zip` from the [llama.cpp b6092 release](https://github.com/ggml-org/llama.cpp/releases/tag/b6092). Extract the server and the accompanying DLLs into a `runtime` folder next to `src`. Check that `runtime/llama-server.exe` exists.
3. Download [Qwen2.5-0.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf) as `runtime/qwen.gguf`.
4. From the project folder, run `python src/app.py`. Keep the terminal open. If the browser does not open automatically, copy the printed loopback URL. Stop the app with Ctrl+C.
5. Choose **04 Sudden closure**, **ReAct + Reflection**, and seed **17**. Click **Run simulation** and step through the room closure, evaluation, and revised decision.

The model and server remain local after setup. The app creates `episodes.sqlite` and `model.log` in the project folder during a live run.

## Check the recorded results

Run `python src/tests.py` from the project folder. The tests use the captured model responses to verify the decisions and check all 126 trials. This check does not require downloading the local model.

See [third-party notices](THIRD%20PARTY.txt) for upstream versions and licenses.
