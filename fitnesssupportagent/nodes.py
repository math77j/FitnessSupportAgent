"""
LangGraph nodes for the FitnessSupportAgent.

Contains the core orchestration nodes for the agentic workflow.
"""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage

from .demo_data import CATALOG, ISSUE_PLAYBOOKS
from .llm import get_chat_model, groq_is_configured
from .services import classify_issue_text
from .state import IssueTicket, SupportState


def _record_event(
    state: SupportState,
    emitter_kind: str,
    emitter_name: str,
    detail: str,
    ticket_id: str | None = None,
) -> dict[str, Any]:
    events = list(state.get("events", []))
    event: dict[str, Any] = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "emitter_kind": emitter_kind,
        "emitter_name": emitter_name,
        "detail": detail,
    }
    if ticket_id:
        event["ticket_id"] = ticket_id

    events.append(event)
    return {"events": events}


# ============================================================================
# CORE NODES
# ============================================================================

def append_user_message(state: SupportState) -> dict[str, Any]:
    """Append the user's message to the conversation."""
    message = state.get("user_message", "").strip()
    if not message:
        return {}

    messages = list(state.get("messages", []))
    if not messages or messages[-1]["role"] != "user" or messages[-1]["content"] != message:
        messages.append({"role": "user", "content": message})

    update = {"messages": messages, "assistant_message": "", "handoff": None, "awaiting_issue": False}
    update.update(_record_event(state, "node", "append_user_message", f"Captured user message: {message}"))
    return update


def identify_model_node(state: SupportState) -> dict[str, Any]:
    """Node that handles model identification (delegates to catalog service)."""
    from .service_nodes import catalog_service_node

    # Use the catalog service node
    return catalog_service_node(state)


def ask_for_model_node(state: SupportState) -> dict[str, Any]:
    """Node that asks the user for model information."""
    from .demo_data import CATALOG

    update = {"assistant_message": state.get("assistant_message", "")}
    update.update(_record_event(state, "node", "ask_for_model_node", "Awaiting model or serial number from customer."))
    return update


def ask_for_issue_node(state: SupportState) -> dict[str, Any]:
    model_match = state.get("model_match") or {}
    model_name = model_match.get("display_name") or state.get("customer_model", "your FitForge model")
    update = {
        "assistant_message": (
            f"I identified your FitForge model as {model_name}. "
            "Please describe the issue you want help with."
        ),
        "awaiting_issue": True,
    }
    update.update(_record_event(state, "node", "ask_for_issue_node", f"Confirmed model {model_name}; awaiting issue details."))
    return update


def route_after_model_check(state: SupportState) -> str:
    """Route to appropriate node after model check."""
    if state.get("awaiting_model"):
        return "ask_for_model"
    if state.get("awaiting_issue"):
        return "ask_for_issue"
    
    # Check if there's an active ticket waiting for customer input (follow-up response)
    tickets = state.get("tickets", [])
    active_ticket_id = state.get("active_ticket_id")
    if active_ticket_id and tickets:
        for ticket in tickets:
            if ticket["id"] == active_ticket_id and ticket.get("status") == "waiting_customer":
                # User is responding to an ongoing troubleshooting step - continue with existing ticket
                return "solve_ticket"
    
    # Otherwise, user is describing a new issue
    return "create_tickets"


# ============================================================================
# MULTI-ISSUE ROUTER
# ============================================================================

def _multi_issue_marker(text: str) -> bool:
    """Check if the message contains multiple issues."""
    return bool(re.search(r"\b(also|another issue|separately|new issue|plus)\b", text, re.I))


def _split_issue_segments(text: str) -> list[str]:
    """Split a message into separate issue segments."""
    if not _multi_issue_marker(text):
        return [text.strip()]

    pieces = re.split(r"\b(?:also|another issue|separately|new issue|plus)\b", text, flags=re.I)
    segments = [piece.strip(" ,.;:") for piece in pieces if piece.strip(" ,.;:")]
    return segments or [text.strip()]


def _user_conclusion(text: str) -> str:
    """Determine if the user's message indicates resolution or blockage."""
    normalized = text.lower()
    if any(marker in normalized for marker in ["fixed", "resolved", "it worked", "working now", "yes, it worked", "that solved it"]):
        return "resolved"

    if any(marker in normalized for marker in ["still", "no change", "not yet", "same issue", "didn't", "doesn't", "nope", "fails"]):
        return "blocked"

    return "unclear"


def _create_ticket(model_id: str, segment: str) -> IssueTicket:
    """Create a new ticket from an issue segment."""
    issue_type, title = classify_issue_text(segment)
    return {
        "id": f"TKT-{uuid4().hex[:6].upper()}",
        "title": title,
        "issue_type": issue_type,
        "model_id": model_id,
        "status": "open",
        "current_step": 0,
        "notes": [f"Created from message segment: {segment.strip()}"],
    }


def create_tickets_node(state: SupportState) -> dict[str, Any]:
    """
    Create ticket(s) from the user message.

    Handles multi-issue by splitting into separate segments.
    """
    if state.get("awaiting_model") or state.get("awaiting_issue"):
        return {}

    model_id = state.get("customer_model")
    if not model_id:
        return {}

    segments = _split_issue_segments(state.get("user_message", ""))
    tickets = list(state.get("tickets", []))
    created = [_create_ticket(model_id, segment) for segment in segments]
    tickets.extend(created)

    update = {
        "tickets": tickets,
        "active_ticket_id": created[0]["id"],
        "assistant_message": (
            f"I opened {len(created)} ticket(s). I'll work on {created[0]['id']} first."
            if len(created) > 1
            else ""
        ),
    }
    update.update(_record_event(state, "node", "create_tickets_node", f"Opened {len(created)} ticket(s).", ticket_id=created[0]["id"]))
    return update





# ============================================================================
# TICKET SOLVER (simplified - uses service nodes)
# ============================================================================

def solve_ticket_node(state: SupportState) -> dict[str, Any]:
    """
    Solve ticket node - Main troubleshooting logic.

    This node coordinates with service nodes for:
    - Retrieval (RAG for manual context)
    - Warranty check
    - Parts lookup
    - Payment (if needed)
    - Order (if needed)
    """
    from .service_nodes import (
        handoff_service_node,
        order_service_node,
        parts_service_node,
        payment_service_node,
        retrieval_service_node,
        warranty_service_node,
    )
    from .demo_data import CATALOG

    if state.get("awaiting_model"):
        return {}

    tickets = list(state.get("tickets", []))
    ticket = None
    for t in tickets:
        if t["id"] == state.get("active_ticket_id"):
            ticket = t
            break

    if ticket is None:
        return {"assistant_message": "I need one active issue ticket before I can troubleshoot."}

    model_id = state["customer_model"]
    issue_type = ticket.get("issue_type")
    playbook = ISSUE_PLAYBOOKS.get(issue_type, {})
    steps = playbook.get("steps", [])
    current_step = int(ticket.get("current_step", 0))
    conclusion = _user_conclusion(state.get("user_message", ""))

    # Check if user wants a part
    if issue_type == "parts_request" or "part" in state.get("user_message", "").lower()[:50]:
        # Run parts workflow
        parts_result = parts_service_node(state)
        if parts_result.get("parts_result", {}).get("success"):
            parts_state = {**state, **parts_result}

            # Check warranty
            warranty_result = warranty_service_node(parts_state)
            warranty_data = warranty_result.get("warranty_result", {}).get("data", {})
            warranty_state = {**parts_state, **warranty_result}

            # Update ticket with warranty
            ticket["warranty"] = warranty_data

            if warranty_data.get("covered"):
                # Warranty covers - place order directly
                order_result = order_service_node(warranty_state)
                order_data = order_result.get("order_result", {}).get("data", {})

                ticket["status"] = "resolved"
                ticket["part_order"] = order_data
                ticket["notes"].append("Warranty covered - order placed automatically")

                model_name = CATALOG[model_id]["display_name"]
                return {
                    "tickets": tickets,
                    "assistant_message": (
                        f"Warranty covers the {order_data.get('part_name')} for {model_name}. "
                        f"I placed order {order_data.get('order_id')} and it should arrive in about {order_data.get('eta_days')} days."
                    ),
                    **(_record_event(state, "node", "solve_ticket_node", "Warranty covered - order placed", ticket_id=ticket["id"])),
                }
            else:
                # Not covered - collect payment then order
                payment_result = payment_service_node(warranty_state)
                payment_state = {**warranty_state, **payment_result}
                order_result = order_service_node(payment_state)

                payment_data = payment_result.get("payment_result", {}).get("data", {})
                order_data = order_result.get("order_result", {}).get("data", {})

                ticket["payment"] = payment_data
                ticket["part_order"] = order_data
                ticket["status"] = "resolved"
                ticket["notes"].append("Payment collected - order placed")

                model_name = CATALOG[model_id]["display_name"]
                return {
                    "tickets": tickets,
                    "assistant_message": (
                        f"The {order_data.get('part_name')} is not covered in this mock warranty check. "
                        f"Payment {payment_data.get('payment_id')} was authorized for ${payment_data.get('amount')}, "
                        f"and order {order_data.get('order_id')} was placed."
                    ),
                    **(_record_event(state, "node", "solve_ticket_node", "Payment collected - order placed", ticket_id=ticket["id"])),
                }
        else:
            # No part available - escalate
            handoff_result = handoff_service_node(state)
            ticket["status"] = "escalated"
            return {
                "tickets": tickets,
                "handoff": handoff_result.get("handoff"),
                "assistant_message": handoff_result.get("assistant_message", "Escalating to human agent."),
                **(_record_event(state, "node", "solve_ticket_node", "Escalated - no part available", ticket_id=ticket["id"])),
            }

    # Check for resolution
    if conclusion == "resolved":
        ticket["status"] = "resolved"
        ticket["notes"].append("Customer reported the issue was resolved.")
        model_name = CATALOG[model_id]["display_name"]
        update = {
            "tickets": tickets,
            "assistant_message": f"Great. I've marked ticket {ticket['id']} as resolved for {model_name}.",
        }
        update.update(_record_event(state, "node", "solve_ticket_node", "Customer reported resolved", ticket_id=ticket["id"]))
        return update

    # Check if we've exhausted all steps
    if conclusion == "blocked" and current_step >= len(steps):
        ticket["status"] = "escalated"
        handoff_result = handoff_service_node(state)
        update = {
            "tickets": tickets,
            "handoff": handoff_result.get("handoff"),
            "assistant_message": handoff_result.get("assistant_message", "Handing off to human agent."),
        }
        update.update(_record_event(state, "node", "solve_ticket_node", "Escalated after exhausting steps", ticket_id=ticket["id"]))
        return update

    # Get manual context via retrieval service
    retrieval_result = retrieval_service_node(state)
    retrieval_data = retrieval_result.get("retrieval_result", {}).get("data", {})
    manual_context = retrieval_data.get("context", "")

    # Determine next step
    if current_step == 0:
        next_step = steps[0]
        ticket["current_step"] = 1
    elif current_step < len(steps):
        # We still have steps left to try
        next_step = steps[current_step]
        ticket["current_step"] = current_step + 1
    else:
        # All steps exhausted - escalate
        ticket["status"] = "escalated"
        handoff_result = handoff_service_node(state)
        update = {
            "tickets": tickets,
            "handoff": handoff_result.get("handoff"),
            "assistant_message": handoff_result.get("assistant_message", "I've exhausted all troubleshooting steps. Escalating to specialist."),
        }
        update.update(_record_event(state, "node", "solve_ticket_node", "All steps exhausted, escalating", ticket_id=ticket["id"]))
        return update

    ticket["status"] = "waiting_customer"
    ticket["notes"].append(f"Asked step {ticket['current_step']}: {next_step}")

    # Draft response with LLM if available
    if groq_is_configured():
        try:
            llm = get_chat_model()
            model_name = CATALOG[model_id]["display_name"]
            response_prompt = [
                SystemMessage(
                    content=(
                        "You are a helpful FitForge support agent. Use the manual context to write one concise troubleshooting reply. "
                        "Do not invent facts. Keep it under 120 words and include the next step."
                    )
                ),
                HumanMessage(
                    content=(
                        f"Model: {model_name}\n"
                        f"Issue title: {ticket.get('title')}\n"
                        f"Current user message: {state.get('user_message')}\n"
                        f"Next step to ask: {next_step}\n\n"
                        f"Retrieved manual context:\n{manual_context}"
                    )
                ),
            ]
            assistant_message = llm.invoke(response_prompt).content.strip()
        except Exception:
            assistant_message = None
    else:
        assistant_message = None

    if not assistant_message:
        assistant_message = f"{manual_context}\n\nPlease try: {next_step}\nReply with yes/no and what happened."

    update = {
        "tickets": tickets,
        "assistant_message": assistant_message,
    }
    update.update(_record_event(state, "node", "solve_ticket_node", f"Step {ticket['current_step']}: {next_step}", ticket_id=ticket["id"]))
    return update


def finalize_response_node(state: SupportState) -> dict[str, Any]:
    """Finalize the assistant's response for display."""
    assistant_message = state.get("assistant_message", "").strip()
    if not assistant_message:
        assistant_message = "I'm ready. Please share the issue details or the model/serial number."

    messages = list(state.get("messages", []))
    if not messages or messages[-1]["role"] != "assistant" or messages[-1]["content"] != assistant_message:
        messages.append({"role": "assistant", "content": assistant_message})

    update = {"messages": messages, "assistant_message": assistant_message}
    update.update(_record_event(state, "node", "finalize_response_node", "Prepared assistant reply."))
    return update





def run_agent_turn(graph: Any, state: SupportState, user_message: str) -> SupportState:
    """Run a single turn of the agent with a user message."""
    working_state = deepcopy(state)
    working_state["user_message"] = user_message
    return graph.invoke(working_state)