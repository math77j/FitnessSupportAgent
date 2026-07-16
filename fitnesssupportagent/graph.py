"""
LangGraph workflow for the FitnessSupportAgent.

Simplified workflow:
1. Capture user message
2. Identify model (or ask for it)
3. Create tickets from issue description
4. Solve active ticket
5. Finalize response
"""

from __future__ import annotations

import warnings

# Suppress LangGraph checkpoint deprecation warning
# This is safe - allowed_objects default will only change in a future major version
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    from langgraph.graph import END, START, StateGraph

from .nodes import (
    append_user_message,
    ask_for_model_node,
    ask_for_issue_node,
    create_tickets_node,
    finalize_response_node,
    identify_model_node,
    route_after_model_check,
    solve_ticket_node,
)
from .state import SupportState, create_default_state


def build_demo_graph():
    """
    Build the main agentic workflow graph.

    Flow:
    1. START -> append_user_message -> identify_model
    2. identify_model -> (ask_for_model | ask_for_issue | create_tickets)
    3. ask_for_model/ask_for_issue -> finalize_response
    4. create_tickets -> solve_ticket
    5. solve_ticket -> finalize_response -> END
    """
    workflow = StateGraph(SupportState)

    # Core nodes
    workflow.add_node("append_user_message", append_user_message)
    workflow.add_node("identify_model", identify_model_node)
    workflow.add_node("ask_for_model", ask_for_model_node)
    workflow.add_node("ask_for_issue", ask_for_issue_node)
    workflow.add_node("create_tickets", create_tickets_node)
    workflow.add_node("solve_ticket", solve_ticket_node)
    workflow.add_node("finalize_response", finalize_response_node)

    # Main flow
    workflow.add_edge(START, "append_user_message")
    workflow.add_edge("append_user_message", "identify_model")
    workflow.add_conditional_edges(
        "identify_model",
        route_after_model_check,
        {
            "ask_for_model": "ask_for_model",
            "ask_for_issue": "ask_for_issue",
            "create_tickets": "create_tickets",
            "solve_ticket": "solve_ticket",
        },
    )

    # Fallback paths
    workflow.add_edge("ask_for_model", "finalize_response")
    workflow.add_edge("ask_for_issue", "finalize_response")

    # Main troubleshooting path
    workflow.add_edge("create_tickets", "solve_ticket")
    workflow.add_edge("solve_ticket", "finalize_response")

    # End
    workflow.add_edge("finalize_response", END)

    return workflow.compile(debug=False)


__all__ = ["build_demo_graph", "create_default_state"]
