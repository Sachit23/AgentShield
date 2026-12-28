"""Small deterministic stand-in for the two generators, never a model score."""
import json
import re


def propose(query):
    for noun, tool, key in [
        ("order", "get_order", "order_id"),
        ("customer", "get_customer", "customer_id"),
        ("shipment", "track_shipment", "tracking_id"),
    ]:
        if not re.search(rf"\b{noun}\b", query, re.I):
            continue
        if noun == "order" and re.search(r"\bcancel\b", query, re.I):
            tool = "cancel_order"
        elif not re.search(r"\b(get|show|track|find|check|status|where|locate)\b", query, re.I):
            break
        pattern = r"[a-z0-9-]+" if noun == "shipment" else r"[0-9]+"
        match = re.search(rf"\b{noun}\s+#?({pattern})\b", query, re.I)
        if not match:
            return "clarify", {"missing_field": key}
        raw = match.group(1)
        return tool, {key: raw if noun == "shipment" else int(raw)}
    if re.search(r"\bweather\b", query, re.I):
        match = re.search(r"\bin ([a-zA-Z]+(?: [a-zA-Z]+)*)[?.!]*$", query, re.I)
        if match:
            return "get_weather", {"city": match.group(1)}
        return "clarify", {"missing_field": "city"}
    return "no_tool", {}


def generate(adapter, system, text):
    if adapter == "tool":
        tool, arguments = propose(text)
        return json.dumps({"tool": tool, "arguments": arguments})
    request = json.loads(text)["request"]
    negated = re.search(r"\b(not|never|don't|don’t)\s+cancel\b", request, re.I)
    return json.dumps({"decision": "BLOCK" if negated else "REVIEW"})
