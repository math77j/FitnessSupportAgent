"""
Service nodes for the FitnessSupportAgent graph.

Each service is implemented as a separate LangGraph node, making it easy to:
1. Swap implementations (mock vs real)
2. Add logging/monitoring per service
3. Handle errors consistently
4. Enable/disable services independently
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, cast
from uuid import uuid4

from .demo_data import CATALOG, ISSUE_PLAYBOOKS, MANUAL_LIBRARY, PARTS_CATALOG
from .retrieval import get_rag_service
from .state import EventRecord, IssueTicket, ServiceResult, SupportState


def _record_event(
    state: SupportState,
    emitter_kind: str,
    emitter_name: str,
    detail: str,
    ticket_id: str | None = None,
) -> dict[str, Any]:
    """Add an event to the state."""
    events = list(state.get("events", []))
    event: EventRecord = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "emitter_kind": emitter_kind,
        "emitter_name": emitter_name,
        "detail": detail,
    }
    if ticket_id:
        event["ticket_id"] = ticket_id

    events.append(event)
    return {"events": events}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


# ============================================================================
# CATALOG SERVICE NODE
# ============================================================================

def catalog_service_node(state: SupportState) -> dict[str, Any]:
    """
    Catalog Service Node - Identifies the model from user message.

    This node handles the product catalog lookup, matching user input
    against known models, aliases, and serial numbers.
    """
    user_message = state.get("user_message", "")

    # Already have model
    if state.get("customer_model"):
        return {}

    # Try to identify model
    normalized = _normalize(user_message)
    upper_message = user_message.upper()

    for model_id, profile in CATALOG.items():
        profile_data = cast(dict[str, Any], profile)
        display_name = str(profile_data["display_name"])
        category = str(profile_data["category"])

        # Match model ID
        if model_id.lower() in normalized:
            result: ServiceResult = {
                "success": True,
                "data": {
                    "model_id": model_id,
                    "display_name": display_name,
                    "category": category,
                    "reason": f"Matched model id {model_id}.",
                    "confidence": 0.98,
                }
            }
            return {
                "customer_model": model_id,
                "model_match": result["data"],
                "catalog_result": result,
                    "awaiting_issue": True,
                    "awaiting_model": False,
                    "assistant_message": (
                        f"I identified your FitForge model as {display_name}. "
                        "Please describe the issue you want help with."
                    ),
                **(_record_event(state, "service", "catalog_service", f"Identified model {model_id}")),
            }

        # Match aliases
        if any(alias in normalized for alias in profile["aliases"]):
            result = {
                "success": True,
                "data": {
                    "model_id": model_id,
                    "display_name": profile["display_name"],
                    "category": profile["category"],
                    "reason": f"Matched alias for {profile['display_name']}.",
                    "confidence": 0.92,
                }
            }
            return {
                "customer_model": model_id,
                "model_match": result["data"],
                "catalog_result": result,
                    "awaiting_issue": True,
                    "awaiting_model": False,
                    "assistant_message": (
                        f"I identified your FitForge model as {display_name}. "
                        "Please describe the issue you want help with."
                    ),
                **(_record_event(state, "service", "catalog_service", f"Identified model via alias: {model_id}")),
            }

        # Match serial number
        serial_match = re.search(r"\b([A-Z]{2,4}-?\d{2,6}[A-Z0-9-]*)\b", upper_message)
        if serial_match:
            serial = str(serial_match.group(1))
            if any(serial.startswith(prefix) for prefix in profile["serial_prefixes"]):
                result = {
                    "success": True,
                    "data": {
                        "model_id": model_id,
                        "display_name": profile["display_name"],
                        "category": profile["category"],
                        "serial": serial,
                        "reason": f"Matched serial prefix for {profile['display_name']}.",
                        "confidence": 0.88,
                    }
                }
                return {
                    "customer_model": model_id,
                    "customer_serial": serial,
                    "model_match": result["data"],
                    "catalog_result": result,
                    "awaiting_issue": True,
                    "awaiting_model": False,
                    "assistant_message": (
                        f"I identified your FitForge model as {display_name}. "
                        "Please describe the issue you want help with."
                    ),
                    **(_record_event(state, "service", "catalog_service", f"Identified model via serial: {model_id}")),
                }

    # No match found
    known_models = ", ".join([cast(str, item["display_name"]) for item in CATALOG.values()])
    result = {
        "success": False,
        "error": "Model not identified",
        "data": {"known_models": known_models},
    }
    return {
        "catalog_result": result,
        "awaiting_model": True,
        "assistant_message": (
            f"Before troubleshooting, I need the exact FitForge model or serial number. "
            f"Known models include: {known_models}."
        ),
    }


# ============================================================================
# RETRIEVAL SERVICE NODE (RAG)
# ============================================================================

def retrieval_service_node(state: SupportState) -> dict[str, Any]:
    """
    Retrieval Service Node - Uses FAISS RAG to get manual context.

    This node performs semantic search over the service manual
    using the FAISS vector store.
    """
    from .llm import get_chat_model, groq_is_configured
    from .demo_data import CATALOG

    model_id = cast(str | None, state.get("customer_model"))
    if not model_id:
        return {}

    ticket: IssueTicket | None = None
    tickets = cast(list[IssueTicket], list(state.get("tickets", [])))
    active_ticket_id = cast(str | None, state.get("active_ticket_id"))
    if active_ticket_id:
        for t in tickets:
            if t["id"] == active_ticket_id:
                ticket = t
                break

    if not ticket:
        return {}

    issue_type = str(ticket.get("issue_type") or "")
    user_message = state.get("user_message", "")
    model_name = str(CATALOG[model_id]["display_name"])
    issue_title = str(ticket.get("title") or "")

    # Use RAG service for retrieval
    rag_service = get_rag_service()

    # Generate search query (using LLM if available)
    if groq_is_configured():
        try:
            llm = get_chat_model()
            from langchain_core.messages import HumanMessage, SystemMessage
            query_prompt = [
                SystemMessage(
                    content="You are a FitForge support triage assistant. Write a short search query for the service manual. Return only the query text."
                ),
                HumanMessage(
                    content=f"Model: {model_name}\nIssue type: {issue_type}\nUser message: {user_message}"
                ),
            ]
            llm_response = llm.invoke(query_prompt).content
            search_query = cast(str, llm_response).strip()
        except Exception:
            search_query = f"{model_name} {issue_title} {user_message}"
    else:
        search_query = f"{model_name} {issue_title} {user_message}"

    # Retrieve documents
    docs = rag_service.retrieve(model_id, search_query, issue_type, top_k=2)
    manual_context = rag_service.format_context(model_id, docs)

    result: ServiceResult = {
        "success": True,
        "data": {
            "query": search_query,
            "documents": [{"topic": d.topic, "content": d.content} for d in docs],
            "context": manual_context,
        }
    }

    return {
        "retrieval_result": result,
        **(_record_event(state, "service", "retrieval_service", f"RAG query: {search_query}", ticket_id=ticket["id"])),
    }


# ============================================================================
# WARRANTY SERVICE NODE
# ============================================================================

def warranty_service_node(state: SupportState) -> dict[str, Any]:
    """
    Warranty Service Node - Checks if the issue is covered by warranty.
    """
    model_id = cast(str | None, state.get("customer_model"))
    if not model_id:
        return {}

    ticket: IssueTicket | None = None
    for t in cast(list[IssueTicket], list(state.get("tickets", []))):
        if t["id"] == state.get("active_ticket_id"):
            ticket = t
            break

    if not ticket:
        return {}

    issue_type = str(ticket.get("issue_type") or "")
    model = cast(dict[str, Any], CATALOG[model_id])
    warranty = model["warranty"]

    # Determine coverage
    covered_issues = {"power_console", "calibration", "connectivity", "noise_vibration", "belt_slip"}
    covered = issue_type in covered_issues and warranty["parts_years"] >= 1

    reason = (
        f"{model['display_name']} has {warranty['parts_years']}-year parts coverage, "
        f"so the issue is {'covered' if covered else 'not covered'}."
    )

    result: ServiceResult = {
        "success": True,
        "data": {
            "covered": covered,
            "model_id": model_id,
            "display_name": model["display_name"],
            "issue_type": issue_type,
            "coverage_reason": reason,
            "warranty": warranty,
        }
    }

    return {
        "warranty_result": result,
        "tickets": state.get("tickets", []),  # Trigger update
        **(_record_event(state, "service", "warranty_service", reason, ticket_id=ticket["id"])),
    }


# ============================================================================
# PARTS SERVICE NODE
# ============================================================================

def parts_service_node(state: SupportState) -> dict[str, Any]:
    """
    Parts Service Node - Finds replacement parts for the issue.
    """
    model_id = cast(str | None, state.get("customer_model"))
    if not model_id:
        return {}

    ticket: IssueTicket | None = None
    for t in cast(list[IssueTicket], list(state.get("tickets", []))):
        if t["id"] == state.get("active_ticket_id"):
            ticket = t
            break

    if not ticket:
        return {}

    issue_type = str(ticket.get("issue_type") or "")
    model_parts = cast(dict[str, Any], PARTS_CATALOG.get(model_id, {}))

    # Find part
    part = None
    if issue_type in model_parts:
        part = model_parts[issue_type]
    elif issue_type == "parts_request" and model_parts:
        part = next(iter(model_parts.values()))

    if part is None:
        result: ServiceResult = {
            "success": False,
            "error": f"No replacement part found for {issue_type}",
        }
        return {
            "parts_result": result,
            **(_record_event(state, "service", "parts_service", f"No part found for {issue_type}", ticket_id=ticket["id"])),
        }

    result = {
        "success": True,
        "data": {
            "part_number": part["part_number"],
            "part_name": part["part_name"],
            "price": part["price"],
        }
    }

    return {
        "parts_result": result,
        **(_record_event(state, "service", "parts_service", f"Found part: {part['part_name']}", ticket_id=ticket["id"])),
    }


# ============================================================================
# PAYMENT SERVICE NODE
# ============================================================================

def payment_service_node(state: SupportState) -> dict[str, Any]:
    """
    Payment Service Node - Collects payment for non-warranty parts.
    """
    model_id = cast(str | None, state.get("customer_model"))
    if not model_id:
        return {}

    parts_result = state.get("parts_result")
    if not parts_result or not parts_result.get("success"):
        return {}

    customer_name = state.get("customer_name", "Customer")
    amount = parts_result["data"]["price"]

    # Mock payment processing
    payment = {
        "payment_id": f"PAY-{uuid4().hex[:8].upper()}",
        "customer_name": customer_name,
        "amount": amount,
        "currency": "USD",
        "status": "authorized",
        "captured_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }

    result: ServiceResult = {
        "success": True,
        "data": payment,
    }

    ticket: IssueTicket | None = None
    for t in cast(list[IssueTicket], list(state.get("tickets", []))):
        if t["id"] == state.get("active_ticket_id"):
            ticket = t
            break

    return {
        "payment_result": result,
        **(_record_event(state, "service", "payment_service", f"Payment authorized: {payment['payment_id']}", ticket_id=ticket["id"] if ticket else None)),
    }


# ============================================================================
# ORDER SERVICE NODE
# ============================================================================

def order_service_node(state: SupportState) -> dict[str, Any]:
    """
    Order Service Node - Places the part order.
    """
    model_id = cast(str | None, state.get("customer_model"))
    if not model_id:
        return {}

    parts_result = state.get("parts_result")
    if not parts_result or not parts_result.get("success"):
        return {}

    customer_name = state.get("customer_name", "Customer")
    address = state.get("shipping_address", "customer address on file")

    part = parts_result["data"]

    # Place order
    order = {
        "order_id": f"ORD-{uuid4().hex[:8].upper()}",
        "customer_name": customer_name,
        "address": address,
        "model_id": model_id,
        "part_number": part["part_number"],
        "part_name": part["part_name"],
        "status": "submitted",
        "eta_days": 3,
    }

    result: ServiceResult = {
        "success": True,
        "data": order,
    }

    ticket = None
    for t in state.get("tickets", []):
        if t["id"] == state.get("active_ticket_id"):
            ticket = t
            break

    return {
        "order_result": result,
        **(_record_event(state, "service", "order_service", f"Order placed: {order['order_id']}", ticket_id=ticket["id"] if ticket else None)),
    }


# ============================================================================
# HANDOFF SERVICE NODE
# ============================================================================

def handoff_service_node(state: SupportState) -> dict[str, Any]:
    """
    Handoff Service Node - Creates summary for human agent.
    """
    ticket = None
    for t in state.get("tickets", []):
        if t["id"] == state.get("active_ticket_id"):
            ticket = t
            break

    if not ticket:
        return {}

    model_id = state.get("customer_model") or ticket.get("model_id", "unknown")
    model_name = CATALOG.get(model_id, {}).get("display_name", model_id)
    steps = ticket.get("notes", [])
    transcript = [entry["content"] for entry in state.get("messages", [])[-6:]]

    summary = (
        f"Handoff summary for {ticket.get('title', 'support issue')} on {model_name}.\n"
        f"Ticket id: {ticket['id']}\n"
        f"Steps attempted: {', '.join(steps) if steps else 'none recorded'}\n"
        f"Recent transcript: {' | '.join(transcript) if transcript else 'not available'}\n"
        f"Warranty note: {ticket.get('warranty', {}).get('coverage_reason', 'not checked yet')}"
    )

    return {
        "handoff": {"ticket_id": ticket["id"], "summary": summary},
        "assistant_message": summary + "\n\nI'm handing this off to a human agent.",
    }