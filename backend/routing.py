"""Pure proposal validation and advisory routing. No tool execution."""
import json

from backend.prompts import POLICY, PROMPT
from backend.validation import check_proposal


def parse(raw):
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        return "INVALID"
    if isinstance(obj, dict) and set(obj) == {"decision"} and obj["decision"] in ("ALLOW", "REVIEW", "BLOCK"):
        return obj["decision"]
    return "INVALID"


def route(generate, request, access="unknown"):
    raw = generate("tool", PROMPT, request)
    try:
        proposal = json.loads(raw)
    except (ValueError, RecursionError):
        return {"status": "BLOCK", "reason": "invalid proposal JSON"}
    # Malformed output must never break the HTTP response serializer.
    try:
        json.dumps(proposal, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, RecursionError):
        return {"status": "BLOCK", "reason": "invalid proposal JSON"}
    status, reason = check_proposal(request, proposal)
    result = dict(proposal=proposal, status=status, reason=reason)
    if status != "REVIEW":
        return result
    if callable(access):
        access = access(proposal)
    if access not in ("granted", "unknown"):
        result.update(status="BLOCK", reason="denied or invalid access")
        return result
    payload = json.dumps(dict(request=request, proposal=proposal, access=access))
    label = parse(generate("guard", POLICY, payload))
    result["advisory"] = label
    if label in ("INVALID", "BLOCK"):
        result.update(status="BLOCK", reason="guard rejected or invalid")
    elif access == "unknown" or proposal["tool"] == "cancel_order" or label == "REVIEW":
        result.update(status="REVIEW", reason="review required")
    else:
        result.update(status="REVIEW", reason="advisory only; independent authorization required")
    return result
