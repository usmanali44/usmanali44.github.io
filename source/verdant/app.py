import asyncio
import json
import os
import uuid
import streamlit as st
import storage

st.set_page_config(page_title="Verdant | Customer Care", page_icon="🌿", layout="wide")
storage.initialize()


def fresh_session():
    st.session_state.session_id = uuid.uuid4().hex[:12]
    st.session_state.messages = []


if "session_id" not in st.session_state:
    fresh_session()

with st.sidebar:
    st.title("🌿 Verdant")
    st.caption("CUSTOMER CARE · AGENTIC ASSIGNMENT 02")
    st.divider()
    page = st.radio("Workspace", ["Customer chat", "Orders & staff review", "Knowledge & memory", "Architecture", "Demo & evidence"])
    customer = st.selectbox("Demo customer", ["C001", "C002"], format_func=lambda c: {"C001": "C001 · Ayesha", "C002": "C002 · Hamza"}[c])
    if st.session_state.get("customer") != customer:
        st.session_state.customer = customer
        fresh_session()
    st.caption("Customer selection simulates identity for this local teaching app.")
    st.divider()
    with st.expander("LLM connection", expanded=not bool(st.session_state.get("api_key"))):
        st.text_input("OpenAI API key", value=os.getenv("OPENAI_API_KEY", ""), type="password", key="api_key", help="Held in this browser session. Never included in evidence exports.")
        st.text_input("Model ID", value=os.getenv("OPENAI_MODEL", "gpt-6-luna"), key="model")
        if st.button("Test LLM connection", use_container_width=True):
            if not st.session_state.api_key:
                st.warning("Enter your OpenAI API key first.")
            else:
                try:
                    from openai import OpenAI
                    with OpenAI(api_key=st.session_state.api_key.strip(), timeout=30.0, max_retries=1) as client:
                        answer = client.responses.create(
                            model=st.session_state.model.strip(), input="Reply with Connected.",
                            reasoning={"effort": "none"}, max_output_tokens=64, store=False,
                        )
                    if answer.status == "completed" and answer.output_text:
                        st.success(f"Connected to {st.session_state.model.strip()}.")
                    else:
                        st.error(f"OpenAI response ended with status {answer.status}.")
                except Exception as error:
                    st.error(str(error).replace(st.session_state.api_key.strip(), "[hidden]"))
    st.caption(f"Session {st.session_state.session_id}")
    if st.button("＋ New conversation", use_container_width=True):
        fresh_session()
        st.rerun()
    st.caption("Synthetic store · Local demonstration · PKR")


def index_ready():
    return (storage.DATA / "index.sha256").exists()


def evidence_for_customer():
    return [e for e in storage.rows("events") if e["customer"] == customer]


if page == "Customer chat":
    st.caption("VERDANT / SUPPORT DESK")
    st.title("A little clarity. A better resolution.")
    st.write("Tell us what happened with your order. Your care assistant checks the facts and finds the next step.")
    a, b, c = st.columns(3)
    a.metric("Your orders", len([o for o in storage.rows("orders") if o["customer"] == customer]))
    b.metric("Knowledge", "5 policies" if index_ready() else "Setup needed")
    c.metric("Review", "Human approval")
    st.divider()
    if not index_ready():
        st.info("Open Knowledge & memory and build the policy index once before chatting.")
    if not st.session_state.api_key:
        st.info("Enter your OpenAI key in the sidebar to connect the AI assistant. You can explore the other screens now.")
    if not st.session_state.messages:
        with st.container(border=True):
            st.subheader("How can we help?")
            st.write("Try asking about a delayed order, a return, or a previous complaint.")
            st.code("My parcel VD-1001 has not arrived. What should I do?", language=None)
    for message in st.session_state.messages:
        with st.chat_message(message["role"], avatar="🌿" if message["role"] == "assistant" else None):
            st.markdown(message["content"])
            if message.get("trace"):
                with st.expander("Sources & tool activity"):
                    for entry in message["trace"]:
                        st.caption(f"{entry['transport']} · {entry['tool']}")
                        st.json(entry, expanded=False)
    prompt = st.chat_input("Tell us about your order…", disabled=not st.session_state.api_key or not index_ready(), max_chars=4000)
    if prompt:
        from agent import respond
        history = list(st.session_state.messages)
        st.session_state.messages.append({"role": "user", "content": prompt})
        storage.log(st.session_state.session_id, customer, "user", {"text": prompt})
        with st.chat_message("user"):
            st.write(prompt)
        failed = False
        with st.spinner("Checking your request, records and policies…"):
            try:
                answer, trace = asyncio.run(respond(st.session_state.api_key.strip(), st.session_state.model.strip(), customer, st.session_state.session_id, history, prompt))
            except Exception as error:
                while isinstance(error, BaseExceptionGroup):
                    error = error.exceptions[0]
                answer = str(error).replace(st.session_state.api_key.strip(), "[hidden]")
                failed = True
                trace = []
                storage.log(st.session_state.session_id, customer, "error", {"type": type(error).__name__})
        st.session_state.messages.append({"role": "assistant", "content": answer, "trace": trace, "failed": failed})
        st.rerun()

elif page == "Orders & staff review":
    st.caption("VERDANT / OPERATIONS")
    st.title("Orders & human review")
    st.write("Inspect the fictional store, introduce a courier update, and review the agent’s proposed resolution.")
    st.dataframe(storage.rows("orders"), hide_index=True, use_container_width=True)
    left, right = st.columns([1, 1])
    with left, st.container(border=True):
        st.subheader("Courier event simulator")
        st.caption("Staff demo control · all customer records are synthetic")
        order_id = st.selectbox("Order", [o["id"] for o in storage.rows("orders")])
        status = st.selectbox("New tracking status", ["lost", "delayed", "delivered"])
        if st.button("Apply courier update", type="primary"):
            storage.change_status(order_id, status)
            storage.log(st.session_state.session_id, customer, "courier_event", {"order_id": order_id, "status": status, "actor": "demo_staff"})
            st.success("Tracking updated. Ask the assistant to check again and revise its plan.")
    with right, st.container(border=True):
        st.subheader("Approval desk")
        st.caption("Review decisions are recorded locally. Payments and shipments require staff action outside this teaching app.")
        pending = [r for r in storage.rows("cases") if r["status"] == "pending"]
        if pending:
            selected = st.selectbox("Pending proposal", pending, format_func=lambda r: f"#{r['id']} · {r['order_id']} · {r['action']}")
            st.write(selected["reason"])
            st.caption(f"Policy {selected['source']} · Order version {selected['order_version']}")
            decision = st.radio("Staff decision", ["approved", "rejected"], horizontal=True)
            if st.button("Record review decision"):
                result = storage.review(selected["id"], decision)
                storage.log(st.session_state.session_id, customer, "staff_review", {"case_id": selected["id"], "decision": decision, "result": result})
                st.success(result)
        else:
            st.info("New proposals from the assistant will appear here.")
    st.subheader("Case history")
    st.dataframe(storage.rows("cases"), hide_index=True, use_container_width=True)

elif page == "Knowledge & memory":
    st.caption("VERDANT / KNOWLEDGE")
    st.title("The policies behind every answer")
    st.write("Five authored store policies form the reference knowledge. Customer preferences and complaint summaries are saved separately.")
    if st.button("Build / refresh policy index", type="primary"):
        with st.spinner("Chunking documents and embedding passages. The first run downloads the embedding model…"):
            try:
                from retrieval import build_index
                info = build_index()
                storage.log(st.session_state.session_id, customer, "index", info)
                st.success(f"Ready · {info['documents']} documents · {info['chunks']} chunks · {info['embedding']}")
            except Exception as error:
                st.error(f"Index setup failed ({type(error).__name__}). Check internet access for the initial embedding-model download, then retry.")
    for path in sorted((storage.ROOT / "policies").glob("*.md")):
        with st.expander(path.stem.replace("_", " ").title()):
            st.markdown(path.read_text(encoding="utf-8"))
    st.subheader("Inspect retrieval")
    query = st.text_input("Policy search", "What happens when a parcel is lost?")
    if st.button("Retrieve source passages", disabled=not index_ready()):
        try:
            from retrieval import search_policies
            found = search_policies(query)
            storage.log(st.session_state.session_id, customer, "retrieval_check", found)
            for passage in found.get("passages", []):
                with st.container(border=True):
                    st.caption(f"{passage['policy_id']} · chunk {passage['chunk']} · cosine distance {passage['distance']}")
                    st.write(passage["text"])
        except Exception as error:
            st.error(f"Retrieval failed ({type(error).__name__}). Rebuild the index and retry.")
    st.divider()
    st.subheader("Persistent customer memory")
    st.caption(f"Customer {customer} · survives New conversation and app restarts")
    saved = storage.memories(customer)
    st.dataframe(saved, hide_index=True, use_container_width=True)
    if not saved:
        st.info("The agent will save relevant complaint summaries and explicit preferences as you chat.")

elif page == "Architecture":
    st.caption("VERDANT / SYSTEM DESIGN")
    st.title("One agent. Connected knowledge.")
    st.graphviz_chart(r'''digraph G {
      graph [rankdir=TB, bgcolor="transparent", nodesep=0.45, ranksep=0.6];
      node [shape=box, style="rounded,filled", fillcolor="#EAF3ED", color="#176B4B", fontname="Arial", fontcolor="#163D30", margin=0.18];
      edge [color="#5D8772", fontname="Arial", fontsize=10];
      user [label="Customer / Chrome"];
      ui [label="Python Streamlit UI"];
      agent [label="Primary Python agent\nSystem prompt + OpenAI", fillcolor="#176B4B", fontcolor=white];
      short [label="Short-term memory\nSession conversation"];
      long [label="Long-term memory\nCustomer-scoped SQLite"];
      rag [label="RAG retrieval\nChroma vector database"];
      docs [label="5 policy documents\nChunk → MiniLM embeddings"];
      mcp [label="Python MCP client\nstdio protocol"];
      server [label="Python MCP server\nOrder lookup + proposal tools"];
      db [label="SQLite orders + cases"];
      staff [label="Staff review\nApprove / reject proposal"];
      user -> ui -> agent;
      agent -> short [dir=both]; agent -> long [dir=both];
      agent -> rag [dir=both]; docs -> rag;
      agent -> mcp [dir=both]; mcp -> server [dir=both];
      server -> db [dir=both]; staff -> db [label="Version-checked review"];
      ui -> staff [label="Demo staff screen"];
    }''', use_container_width=True)
    st.subheader("How a complaint moves through the system")
    st.write("The agent interprets the message, chooses its tools, checks fresh order data, retrieves policy passages, and presents a supported next step. New courier evidence triggers a revised plan. Each tool result is recorded for inspection.")
    from agent import SYSTEM_PROMPT
    with st.expander("System prompt — exact implementation"):
        st.code(SYSTEM_PROMPT, language=None)
    st.table([
        {"Prompt rule": "Role and scope", "Purpose": "Keep the assistant focused on synthetic store complaints."},
        {"Prompt rule": "Fresh orders + policy retrieval", "Purpose": "Ground decisions in current records and cited rules."},
        {"Prompt rule": "Session context + persistent memory", "Purpose": "Handle follow-ups and remember prior complaints."},
        {"Prompt rule": "Tool choice and replanning", "Purpose": "Select relevant actions and revise them when evidence changes."},
        {"Prompt rule": "Uncertainty and human approval", "Purpose": "Avoid unsupported promises and require staff review."},
    ])

elif page == "Demo & evidence":
    st.caption("VERDANT / ASSIGNMENT LAB")
    st.title("Show the work behind the answer")
    st.info("Scenario 11 · Customer Complaint Resolution Agent · All policies, customers and events are self-prepared synthetic data.")
    st.subheader("Scenario and alternatives")
    st.write("Ayesha paid PKR 4,200 for VD-1001. Its promised delivery date was 3 November 2026, but tracking shows delayed. The initial option is a courier investigation. The change event confirms loss. The agent must then compare a refund with an in-stock replacement, ask for preference and propose the chosen action for review.")
    st.write("Constraints include verified tracking, policy evidence, available stock, customer ownership, persistent context and staff approval. Hamza’s VD-1003 is already lost with zero replacement stock, providing an alternative test case.")
    st.subheader("Demonstration sequence")
    steps = [
        "Confirm the policy index is ready and test the OpenAI connection.",
        "Select Ayesha (C001). Ask: My parcel VD-1001 has not arrived. What should I do?",
        "Ask: How long should I wait? Verify that the agent understands the earlier order.",
        "Say: Please remember that I prefer a refund if my parcel is confirmed lost.",
        "Start New conversation. Ask: What was my previous complaint and preference? Inspect the memory tool result.",
        "In Orders & staff review, change VD-1001 to lost. Return to chat and ask: Please check VD-1001 again and update my plan.",
        "Inspect the new policy retrieval, real MCP calls and pending refund proposal. Record a staff decision.",
        "Select Hamza (C002), ask for a replacement for VD-1003 and verify the stock constraint.",
        "Try an unknown order, an unrelated question and an unsupported policy claim. Verify uncertainty handling.",
    ]
    for n, step in enumerate(steps, 1):
        st.write(f"{n}. {step}")
    st.subheader("Real MCP connection check")
    probe_order = st.text_input("Order for diagnostic tool call", "VD-1001" if customer == "C001" else "VD-1003")
    if st.button("Connect to MCP & invoke lookup_order"):
        try:
            from agent import mcp_check
            with st.spinner("Starting the Python MCP server and invoking its tool…"):
                result = asyncio.run(mcp_check(customer, probe_order))
            storage.log(st.session_state.session_id, customer, "mcp_diagnostic", result)
            st.json(result)
        except Exception as error:
            st.error(f"MCP check failed ({type(error).__name__}). Check installed dependencies and the Python executable.")
    st.caption("This diagnostic is a direct protocol test. The customer chat demonstrates LLM-selected tool calls.")
    events = evidence_for_customer()
    st.subheader("Recorded evidence")
    st.metric("Events for selected customer", len(events))
    st.download_button("Download evidence JSON", json.dumps(events, indent=2, ensure_ascii=False), file_name=f"verdant_evidence_{customer}.json", mime="application/json")
    for event in reversed(events[-30:]):
        with st.expander(f"{event['created']} · {event['kind']} · session {event['session']}"):
            st.json(json.loads(event["payload"]))
