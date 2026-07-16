from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from uuid import uuid4

from .demo_data import CATALOG, ISSUE_PLAYBOOKS, MANUAL_LIBRARY, PARTS_CATALOG


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def list_catalog_overview() -> list[dict[str, str]]:
    return [
        {
            "model_id": model_id,
            "display_name": profile["display_name"],
            "category": profile["category"],
        }
        for model_id, profile in CATALOG.items()
    ]


def identify_model(query: str) -> dict[str, Any] | None:
    normalized = _normalize(query)
    upper_query = query.upper()

    for model_id, profile in CATALOG.items():
        if model_id.lower() in normalized:
            return {
                "model_id": model_id,
                "display_name": profile["display_name"],
                "category": profile["category"],
                "reason": f"Matched model id {model_id}.",
                "confidence": 0.98,
            }

        if any(alias in normalized for alias in profile["aliases"]):
            return {
                "model_id": model_id,
                "display_name": profile["display_name"],
                "category": profile["category"],
                "reason": f"Matched alias for {profile['display_name']}.",
                "confidence": 0.92,
            }

        serial_match = re.search(r"\b([A-Z]{2,4}-?\d{2,6}[A-Z0-9-]*)\b", upper_query)
        if serial_match:
            serial = serial_match.group(1)
            if any(serial.startswith(prefix) for prefix in profile["serial_prefixes"]):
                return {
                    "model_id": model_id,
                    "display_name": profile["display_name"],
                    "category": profile["category"],
                    "serial": serial,
                    "reason": f"Matched serial prefix for {profile['display_name']}.",
                    "confidence": 0.88,
                }

    return None


def classify_issue_text(text: str) -> tuple[str, str]:
    normalized = _normalize(text)

    parts_request_markers = [
        "broken",
        "broke",
        "snapped",
        "cracked",
        "torn",
        "ripped",
        "needs replacement",
        "need replacement",
        "replacement part",
        "replace the",
        "belt is broken",
        "broken belt",
        "new belt",
        "new part",
    ]
    if any(marker in normalized for marker in parts_request_markers):
        return "parts_request", ISSUE_PLAYBOOKS["parts_request"]["title"]

    keyword_map = {
        "power_console": ["won't turn on", "no power", "console", "screen", "display", "power"],
        "belt_slip": ["belt", "slipping", "alignment", "track", "drag"],
        "calibration": ["calibration", "calibrate", "speed mismatch", "sensor"],
        "noise_vibration": ["noise", "noisy", "vibration", "squeak", "rattle", "clicking"],
        "connectivity": ["bluetooth", "wifi", "app", "pair", "connect", "pairing"],
        "parts_request": ["replacement part", "part number", "need a part", "broken", "order part", "spare"],
    }

    scores = {issue_type: 0 for issue_type in ISSUE_PLAYBOOKS}
    for issue_type, keywords in keyword_map.items():
        scores[issue_type] = sum(1 for keyword in keywords if keyword in normalized)

    best_issue_type = max(scores, key=scores.get)
    if scores[best_issue_type] == 0:
        return "general_question", "general support question"

    return best_issue_type, ISSUE_PLAYBOOKS[best_issue_type]["title"]


def retrieve_manual_section(model_id: str, issue_type: str) -> str:
    profile = CATALOG[model_id]
    playbook = ISSUE_PLAYBOOKS[issue_type]
    manual_topic = playbook["manual_topic"]
    manual_text = MANUAL_LIBRARY[model_id][manual_topic]
    return (
        f"{profile['display_name']} manual excerpt for {playbook['title']}: {manual_text}"
    )


def get_issue_playbook(issue_type: str) -> dict[str, Any]:
    return ISSUE_PLAYBOOKS[issue_type]


def get_replacement_part(model_id: str, issue_type: str) -> dict[str, Any] | None:
    model_parts = PARTS_CATALOG.get(model_id, {})
    if issue_type in model_parts:
        return model_parts[issue_type]

    if issue_type == "parts_request" and model_parts:
        return next(iter(model_parts.values()))

    return None


def check_warranty_coverage(model_id: str, issue_type: str, part_name: str | None = None) -> dict[str, Any]:
    profile = CATALOG[model_id]
    warranty = profile["warranty"]

    covered_issues = {"power_console", "calibration", "connectivity", "noise_vibration", "belt_slip"}
    covered = issue_type in covered_issues and warranty["parts_years"] >= 1
    reason = (
        f"{profile['display_name']} has {warranty['parts_years']}-year parts coverage in this demo,"
        f" so the issue is {'covered' if covered else 'not covered'}."
    )

    return {
        "covered": covered,
        "model_id": model_id,
        "display_name": profile["display_name"],
        "issue_type": issue_type,
        "part_name": part_name,
        "coverage_reason": reason,
        "warranty": warranty,
    }


def collect_payment(customer_name: str, amount: float, currency: str = "USD") -> dict[str, Any]:
    return {
        "payment_id": f"PAY-{uuid4().hex[:8].upper()}",
        "customer_name": customer_name,
        "amount": amount,
        "currency": currency,
        "status": "authorized",
        "captured_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }


def place_part_order(
    *,
    customer_name: str,
    address: str,
    model_id: str,
    part_number: str,
    part_name: str,
) -> dict[str, Any]:
    return {
        "order_id": f"ORD-{uuid4().hex[:8].upper()}",
        "customer_name": customer_name,
        "address": address,
        "model_id": model_id,
        "part_number": part_number,
        "part_name": part_name,
        "status": "submitted",
        "eta_days": 3,
    }


def build_handoff_summary(state: dict[str, Any], ticket: dict[str, Any]) -> str:
    model_id = state.get("customer_model") or ticket.get("model_id") or "unknown"
    model_name = CATALOG.get(model_id, {}).get("display_name", model_id)
    steps = ticket.get("notes", [])
    ticket_title = ticket.get("title", "support issue")
    transcript = [entry["content"] for entry in state.get("messages", [])[-6:]]

    return (
        f"Handoff summary for {ticket_title} on {model_name}.\n"
        f"Ticket id: {ticket.get('id')}\n"
        f"Steps attempted: {', '.join(steps) if steps else 'none recorded'}\n"
        f"Recent transcript: {' | '.join(transcript) if transcript else 'not available'}\n"
        f"Warranty note: {ticket.get('warranty', {}).get('coverage_reason', 'not checked yet')}"
    )
