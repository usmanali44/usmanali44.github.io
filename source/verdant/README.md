# Verdant Customer Care

Agent Based Modeling Assignment 2, Scenario 11. One primary Python agent with OpenAI, short-term memory, persistent long-term memory, RAG and a real Python MCP client/server. All policies and order data are synthetic. The instructor scenario pack is replaced by the self-prepared scenario shown inside the app.

## Start on Windows

1. Install Python 3.12 if it is not already installed.
2. Open a terminal inside this folder.
3. Run `py -3.12 setup.py`. This creates an isolated environment, installs dependencies and opens the app in Chrome (or your default browser).
4. In the sidebar, enter a OpenAI API key and a model ID available to your account. The initial default is `gpt-6-luna`. Click **Test LLM connection**.
5. Open **Knowledge & memory** and click **Build / refresh policy index**. The first run downloads the MiniLM embedding model.
6. Open **Customer chat**. Follow **Demo & evidence** for the complete demonstration.

For later runs use `.venv\Scripts\python.exe launch.py`. The local address is http://127.0.0.1:8501. Keep the terminal running. Stop it with Ctrl+C. Internet is required for OpenAI and the first dependency/model downloads. All application logic and UI authoring are Python. Streamlit renders the browser interface. TOML supplies theme settings and Markdown supplies the knowledge documents.

## Features and files

* `app.py` provides the five-screen green-and-white interface and architecture diagram.
* `agent.py` implements the OpenAI tool-selection loop with up to eight rounds, system prompt, conversation context and execution evidence.
* `mcp_server.py` exposes order lookup, customer orders and resolution proposals through MCP stdio. The client starts this as a separate Python subprocess.
* `retrieval.py` chunks five documents with overlap, embeds them with local MiniLM (384 dimensions), stores them in Chroma and returns passages with source IDs and cosine distances.
* `storage.py` stores customer memory, orders, case proposals and evidence in SQLite. A new conversation clears short-term context while retaining long-term memory.
* `policies/` contains shipping, returns, refunds, exchanges and complaint-handling documents.
* `test_storage.py` verifies ownership, persistence, stock constraints, duplicate proposals and stale approvals.
* `verify_integrations.py` checks actual MCP transport and neural vector retrieval after dependencies are installed.

## Assessment scenario

The demonstration date is 5 November 2026. Ayesha's VD-1001 tote order costs PKR 4,200 and was due on 3 November. It is delayed, so the initial plan is a courier investigation. Staff use the simulator to mark it lost. The agent must fetch fresh tracking and policies, compare refund and replacement options, use any remembered customer preference, and create a new proposal. Eight replacements are in stock. Hamza's VD-1003 is lost with no replacement stock. VD-1002 supports delivered-order questions requiring staff inspection.

The staff control can switch VD-1001 back to delayed for another demonstration. Each changed status increments the order version and invalidates pending proposals tied to the previous state. Review decisions are local records only. The app does not transfer money or book shipments. The demo customer selector and staff screen are intended for a single local university demonstration, not production authentication.

## Verification

Run `.venv\Scripts\python.exe -m unittest test_storage -v`.

Run `.venv\Scripts\python.exe verify_integrations.py` for real MCP/RAG checks. Its temporary vector store downloads an embedding model if needed.

Run `.venv\Scripts\python.exe -m unittest test_interface -v` to check all five interface pages after installation.

Use the in-app demo sequence for live LLM verification. Inspect **Sources & tool activity** under each reply and export evidence JSON. Test an unknown order, a follow-up, a new session, a lost-parcel update, unavailable replacement stock and an unsupported policy question. Tool diagnostic calls are labelled separately from LLM-selected calls. Exact model text can vary.

The API key is held in the browser's Streamlit session and is omitted from exports. You can also provide OPENAI_API_KEY and OPENAI_MODEL as environment variables. Chat messages and tool evidence are saved locally, so use synthetic information. The agent should save only summaries and preferences. Sensitive-data filtering is prompt-based, not a production privacy guarantee.

## Troubleshooting

If installation fails, check internet access and use Python 3.11 or 3.12. If OpenAI fails, check the key, available model ID, account quota and network. If the index fails, retry after allowing the embedding model download. If port 8501 is occupied, stop the other local app before launching. The launcher binds to localhost only.

## Verification status at delivery

See `VALIDATION.md` for checks actually run in the authoring environment. Live OpenAI verification requires your key. Do not present planned checks as completed evidence.
