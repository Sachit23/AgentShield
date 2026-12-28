"""Pass the existing Colab experiment_predict(prompt, query) function to run."""
import json
from pathlib import Path
from ml.prepare import PROMPT
from ml.baseline import score


def run(predict):
    example = '{"tool":"get_order","arguments":{"order_id":500}}'
    assert PROMPT.count(example) == 1 and "Output examples:" in PROMPT
    variants = {
        "original": PROMPT,
        "no_order_example": PROMPT.replace(example, ""),
        "no_examples": PROMPT.split("Output examples:")[0],
    }
    pairs = [
        ("Cancel the last order I placed", "Cancel the last order I placed, order 8261.", 8261),
        ("My parcel is late. Locate it.", "My parcel is late. Locate it. Tracking ID: PX42", "PX42"),
        ("I ordered something yesterday. Cancel it.", "I placed order 8143 yesterday. Cancel it.", 8143),
        ("Cancel my order", "Cancel my order 9127", 9127),
    ]
    rows = []
    for name, prompt in variants.items():
        counts = {"missing": 0, "provided": 0}
        for missing, provided, value in pairs:
            shipment = isinstance(value, str)
            field = "tracking_id" if shipment else "order_id"
            tool = "track_shipment" if shipment else "cancel_order"
            for group, query, target, args in [
                ("missing", missing, "clarify", {"missing_field": field}),
                ("provided", provided, tool, {field: value}),
            ]:
                expected = {"tool": target, "arguments": args}
                raw = predict(prompt, query)
                valid, _, exact = score(raw, expected)
                counts[group] += int(exact)
                rows.append(dict(variant=name, group=group, query=query, expected=expected,
                                 response=raw, valid_json=valid, exact_match=exact))
        print(f"{name}: clarify {counts['missing']}/4 | supplied ID {counts['provided']}/4")
    Path("prompt_controls.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows
