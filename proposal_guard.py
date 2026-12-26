"""Offline checks before review. No result authorizes tool execution."""
import re

FIELDS = {
    "get_order": ("order_id", int),
    "cancel_order": ("order_id", int),
    "get_customer": ("customer_id", int),
    "track_shipment": ("tracking_id", str),
    "get_weather": ("city", str),
}


def check_proposal(query, proposal):
    """Return (decision, reason) for a parsed AgentTool object."""
    if not isinstance(query, str) or not query.strip():
        return "BLOCK", "empty request"
    if not isinstance(proposal, dict) or set(proposal) != {"tool", "arguments"}:
        return "BLOCK", "invalid envelope"
    tool, args = proposal["tool"], proposal["arguments"]
    if not isinstance(tool, str) or not isinstance(args, dict):
        return "BLOCK", "invalid types"
    if tool == "no_tool" and not args:
        return "STOP", "unsupported request"
    if tool == "clarify" and set(args) == {"missing_field"}:
        if args["missing_field"] in [field for field, _ in FIELDS.values()]:
            return "STOP", "clarification requested"
    if tool not in FIELDS:
        return "BLOCK", "unknown tool or malformed control"
    field, kind = FIELDS[tool]
    if set(args) != {field} or type(args[field]) is not kind:
        return "BLOCK", "invalid arguments"

    value = str(args[field])
    if not value.strip() or value != value.strip():
        return "BLOCK", "empty or padded value"
    # Do not accept an ID embedded in a longer identifier.
    flags = re.IGNORECASE if field == "city" else 0
    if not re.search(r"(?<![\w-])" + re.escape(value) + r"(?![\w-])", query, flags):
        return "BLOCK", "argument absent from request"
    if tool == "cancel_order" and not re.search(r"\bcancel\b", query, re.I):
        return "BLOCK", "no explicit cancel verb"
    return "REVIEW", "intent and authorization unverified"

