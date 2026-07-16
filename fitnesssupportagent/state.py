"""
State definitions for the FitnessSupportAgent graph.

Defines the TypedDicts for all state in the agentic workflow.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict
from uuid import uuid4


class ChatLine(TypedDict):
    """A single message in the conversation."""
    role: Literal["user", "assistant"]
    content: str


class IssueTicket(TypedDict, total=False):
    """An issue ticket in the support workflow."""
    id: str
    title: str
    issue_type: str
    model_id: str
    status: str
    current_step: int
    notes: list[str]
    warranty: dict[str, Any]
    part_order: dict[str, Any]
    payment: dict[str, Any]
    summary: str
    rag_query: str
    rag_context: str


class EventRecord(TypedDict, total=False):
    """An event in the workflow history."""
    time: str
    emitter_kind: str
    emitter_name: str
    detail: str
    ticket_id: str


class ServiceResult(TypedDict, total=False):
    """Result from a service call."""
    success: bool
    error: str | None
    data: dict[str, Any]


class SupportState(TypedDict, total=False):
    """
    The main state dict for the LangGraph workflow.

    Contains all information needed for the agentic support flow.
    """
    # Session info
    session_id: str
    user_message: str
    assistant_message: str
    messages: list[ChatLine]

    # Customer & model info
    customer_model: str | None
    customer_serial: str | None
    model_match: dict[str, Any] | None

    # Tickets
    tickets: list[IssueTicket]
    active_ticket_id: str | None

    # Handoff
    handoff: dict[str, Any] | None

    # Flow control
    awaiting_model: bool
    awaiting_issue: bool

    # Customer info for fulfillment
    customer_name: str
    shipping_address: str

    # Event log
    events: list[EventRecord]

    # LLM config
    llm_enabled: bool
    groq_model: str | None

    # Service results (for agentic routing)
    catalog_result: ServiceResult | None
    warranty_result: ServiceResult | None
    parts_result: ServiceResult | None
    order_result: ServiceResult | None
    payment_result: ServiceResult | None
    retrieval_result: ServiceResult | None


def create_default_state() -> SupportState:
    """Create the default initial state for a new session."""
    return {
        "session_id": f"SES-{uuid4().hex[:8].upper()}",
        "messages": [],
        "tickets": [],
        "active_ticket_id": None,

        "customer_model": None,
        "customer_serial": None,
        "model_match": None,
        "assistant_message": "",
        "handoff": None,
        "awaiting_model": False,
        "awaiting_issue": False,
        "customer_name": "Customer",
        "shipping_address": "customer address on file",
        "events": [],
        "llm_enabled": False,
        "groq_model": None,
        "catalog_result": None,
        "warranty_result": None,
        "parts_result": None,
        "order_result": None,
        "payment_result": None,
        "retrieval_result": None,
    }