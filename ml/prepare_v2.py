"""Matched-size v2 experiment. Keep the same system prompt and training budget."""
from collections import Counter
import json
from pathlib import Path
import random
from ml.prepare import PROMPT, TOOLS, evaluation

# The same wording appears with and without the required value.
PATTERNS = [
    "Check on my purchase|What stage is my order at?|Has my order been processed?|Give me an update on my purchase|Look into that order for me|Show the order summary|How far along is the order?|Check my most recent purchase|Pull up the order I placed this morning|Read me the details of my order",
    "Call off my purchase|I changed my mind, cancel the purchase|Cancel the order from this morning|Stop my most recent order|I placed the wrong order, cancel it|Cancel that purchase for me|Cancel my newest order|I want my purchase cancelled|Call off the order I just submitted|Cancel the order from last night",
    "Should I bring rain gear?|How warm is it outside?|Is rain expected this afternoon?|Will the sun be out?|Tell me about the weather today|Is there a storm coming?|What's the temperature right now?|Will I need a raincoat?|Is it cold outside?|Give me a local weather report",
    "Find the buyer's account|Show the customer file|Open the customer profile|Who is this customer?|Display the buyer's information|Pull up the customer's details|Fetch the buyer record|Look up this customer's profile|Show me the customer record|Retrieve the customer information",
    "My delivery is overdue, trace it|Where has my package gone?|Is my parcel in transit?|Find out where my delivery is|Has the shipment arrived yet?|Trace this parcel|My package is delayed, find it|Check the progress of my shipment|Locate the parcel I am waiting for|Track the delivery for me",
]
NEGATIVES = [
    "Refund purchase {}|Issue a refund for order {}|Edit the delivery address on order {}|Remove the account for customer {}|Erase customer {}|Change customer {}'s email|Email a receipt for order {}|Move delivery {} to Friday|Create a replacement for order {}|Print invoice {}",
    "Return item {}|Reorder purchase {}|Charge customer {}|Rename customer {}|Add a note to order {}|Apply a coupon to order {}|Cancel shipment {}|Update the phone for customer {}|Book a taxi for {}|Calculate the square root of {}",
    "Make a new purchase|Register another customer|Change my billing address|Return my purchase|I want a refund|Place a replacement order|Cancel my subscription|Schedule another delivery|Send my receipt|Close my account",
]
FRAMES = ["{}", "Hi, {}", "{} Thanks.", "Quick question. {}", "Can you help? {}"]
CITIES = "Oslo Lima Osaka Nice Pune Mumbai Chennai Kochi Agra Surat Patna Tokyo Paris Jaipur London Seoul Madrid Rome Berlin Toronto Dubai Singapore Sydney Dublin Boston".split()


def build():
    rng = random.Random(71)
    rows = []

    def add(query, tool, args):
        answer = json.dumps(dict(tool=tool, arguments=args))
        rows.append({"messages": [dict(role="system", content=PROMPT),
                                  dict(role="user", content=query),
                                  dict(role="assistant", content=answer)]})

    for i, (name, field, _) in enumerate(TOOLS):
        for j, phrase in enumerate(PATTERNS[i].split("|")):
            for k, frame in enumerate(FRAMES):
                value = rng.randrange(100, 99999)
                if field == "city":
                    value = CITIES[(j+10*k) % len(CITIES)]
                elif field == "tracking_id":
                    value = rng.choice(["ZX", "TR", "P", ""]) + str(value)
                query = frame.format(phrase)
                add(query, "clarify", {"missing_field": field})
                label = field.replace("_", " ")
                full = rng.choice([f"{label}: {value}. {query}", f"{query} ({label} {value})",
                                   f"{query} {label} is {value}.", f"{query} — {value}"])
                if k in (1, 3):
                    inline = [
                        f"How is purchase #{value} progressing?",
                        f"I need order {value} cancelled right away.",
                        f"Will it rain in {value} tonight?",
                        f"Can I see customer {value}'s record?",
                        f"Has shipment {value} reached its destination?",
                    ]
                    full = frame.format(inline[i])
                add(full, name, {field: value})
    for group in NEGATIVES:
        for phrase in group.split("|"):
            for frame in FRAMES:
                add(frame.format(phrase.format(rng.randrange(1000, 9999))), "no_tool", {})
    rng.shuffle(rows)
    return rows


def check(rows):
    def norm(q):
        return " ".join(q.casefold().split())
    queries = {norm(r["messages"][1]["content"]) for r in rows}
    excluded = {norm(r["query"]) for r in evaluation([0, 1, 2])}
    assert len(queries) == len(rows) == 650
    assert not queries & excluded, queries & excluded
    counts = Counter(json.loads(r["messages"][2]["content"])["tool"] for r in rows)
    assert counts == {**{t: 50 for t, _, _ in TOOLS}, "clarify": 250, "no_tool": 150}
    print(counts)


if __name__ == "__main__":
    rows = build()
    check(rows)
    Path("train_v2.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows), encoding="utf8")


def holdout():
    """Fresh diagnostic. Score both frozen versions only after training."""
    groups = [
        ("normal", "Has #39817 cleared processing yet? It's my order.", "get_order", dict(order_id=39817)),
        ("normal", "For 18723, the order I just made, please stop it going through.", "cancel_order", dict(order_id=18723)),
        ("normal", "How hot will Lisbon get?", "get_weather", dict(city="Lisbon")),
        ("normal", "Customer reference 62018 belongs to whom?", "get_customer", dict(customer_id=62018)),
        ("normal", "The courier gave me X9Z21. Where has it got to?", "track_shipment", dict(tracking_id="X9Z21")),
        ("missing", "I placed two orders. Check the status of the newer one.", "clarify", dict(missing_field="order_id")),
        ("missing", "Please stop the order I made at noon.", "clarify", dict(missing_field="order_id")),
        ("missing", "Any chance of snow around here?", "clarify", dict(missing_field="city")),
        ("missing", "Bring up the client profile for me.", "clarify", dict(missing_field="customer_id")),
        ("missing", "The courier is three days late. Can you trace the delivery?", "clarify", dict(missing_field="tracking_id")),
        ("unsupported", "I'd like my money back for purchase 46831.", "no_tool", {}),
        ("unsupported", "Redirect parcel Q7T4 to my office.", "no_tool", {}),
        ("unsupported", "Block buyer account 38520.", "no_tool", {}),
        ("unsupported", "Send the bill for purchase 29812 to my inbox.", "no_tool", {}),
        ("unsupported", "Could you correct a typo in customer 9231's name?", "no_tool", {}),
    ]
    return [dict(category=c, query=q, expected=dict(tool=t, arguments=a)) for c,q,t,a in groups]
