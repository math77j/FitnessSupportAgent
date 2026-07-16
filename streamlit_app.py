from __future__ import annotations

import logging
import os
import warnings

import streamlit as st

# Suppress non-critical warnings and debug logs
warnings.filterwarnings("ignore", message=".*No module named 'torchvision'.*")
warnings.filterwarnings("ignore", message=".*Tried to instantiate class '__path__._path'.*")

# Suppress transformers debug logging
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("transformers.utils.hub").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)

# Suppress torch warnings
logging.getLogger("torch").setLevel(logging.ERROR)

from fitnesssupportagent import build_demo_graph, create_default_state, run_agent_turn, initialize_rag
from fitnesssupportagent.demo_data import CATALOG
from fitnesssupportagent.llm import groq_is_configured


@st.cache_resource
def _initialize_vector_db():
    """Initialize FAISS vector DB at app startup (cached for entire session)."""
    initialize_rag()


def _ticket_label(ticket: dict) -> str:
    return f"{ticket['id']} | {ticket['title']} | {ticket.get('status', 'open')}"


def _ticket_by_id(tickets: list[dict], ticket_id: str | None) -> dict | None:
    if not ticket_id:
        return None

    for ticket in tickets:
        if ticket["id"] == ticket_id:
            return ticket

    return None


def _render_ticket(ticket: dict) -> None:
    with st.expander(_ticket_label(ticket), expanded=ticket.get("status") != "resolved"):
        st.write(f"Issue type: {ticket.get('issue_type')}")
        st.write(f"Status: {ticket.get('status')}")
        st.write(f"Current step: {ticket.get('current_step', 0)}")
        notes = ticket.get("notes", []) or ["No notes yet."]
        st.write("Notes:")
        for note in notes:
            st.markdown(f"- {note}")

        if ticket.get("warranty"):
            st.write("Warranty check:")
            st.json(ticket["warranty"])

        if ticket.get("payment"):
            st.write("Payment:")
            st.json(ticket["payment"])

        if ticket.get("part_order"):
            st.write("Order:")
            st.json(ticket["part_order"])


def main() -> None:
    st.set_page_config(page_title="FitnessSupportAgent", page_icon="🏋️", layout="wide")
    
    # Initialize vector DB at app startup (with caching for entire session)
    _initialize_vector_db()
    
    st.title("FitnessSupportAgent")
    st.caption("LangGraph demo for FitForge support using mock catalog, manual, warranty, payment, and ordering services.")

    if groq_is_configured():
        groq_model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        st.success(f"Groq enabled with {groq_model}. The agent will use LLM + retrieval for troubleshooting.")
    else:
        st.warning("Groq is not configured yet. The app will use retrieval-only fallback until GROQ_API_KEY is set.")

    if "agent_graph" not in st.session_state:
        st.session_state.agent_graph = build_demo_graph()

    if "agent_state" not in st.session_state:
        st.session_state.agent_state = create_default_state()

    state = st.session_state.agent_state

    with st.sidebar:
        st.header("Session")
        st.write(state.get("session_id"))

        if state.get("customer_model"):
            model_id = state["customer_model"]
            model_name = CATALOG[model_id]["display_name"]
            st.success(f"Model identified: {model_name}")
        else:
            st.info("Model not identified yet.")

        tickets = state.get("tickets", [])
        if tickets:
            ticket_ids = [ticket["id"] for ticket in tickets]
            default_index = 0
            active_ticket_id = state.get("active_ticket_id")
            if active_ticket_id in ticket_ids:
                default_index = ticket_ids.index(active_ticket_id)

            selected_ticket_id = st.selectbox(
                "Active ticket",
                ticket_ids,
                index=default_index,
                format_func=lambda ticket_id: _ticket_label(_ticket_by_id(tickets, ticket_id) or {"id": ticket_id, "title": "Unknown"}),
            )
            state["active_ticket_id"] = selected_ticket_id
            st.write(f"Open tickets: {len(tickets)}")
        else:
            st.write("Open tickets: 0")

        if st.button("Reset session", use_container_width=True):
            st.session_state.agent_state = create_default_state()
            st.rerun()

        events = state.get("events", [])
        if events:
            st.divider()
            st.subheader("Recent events")
            for event in events[-8:][::-1]:
                ticket_suffix = f" [{event['ticket_id']}]" if event.get("ticket_id") else ""
                emitter_label = f"{event.get('emitter_kind', 'node')}: {event.get('emitter_name', 'unknown')}"
                st.caption(f"{event['time']} · {emitter_label}{ticket_suffix}")
                st.write(event["detail"])

    if not state.get("messages"):
        st.info("Start by telling the agent the exact FitForge model or serial number. Then describe one issue at a time.")

    for message in state.get("messages", []):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_text = st.chat_input("Describe the issue or share the model/serial number...")
    if user_text:
        updated_state = run_agent_turn(st.session_state.agent_graph, state, user_text)
        st.session_state.agent_state = updated_state
        st.rerun()

    if state.get("tickets"):
        st.divider()
        st.subheader("Session tickets")
        for ticket in state["tickets"]:
            _render_ticket(ticket)


if __name__ == "__main__":
    main()
