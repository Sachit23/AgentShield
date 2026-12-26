"""Rebuild the seeded Colab training examples and Step 11 splits."""
import json
import random
from pathlib import Path
from collections import Counter

PROMPT = """
You are a function-calling assistant.

Available tools:

1. get_order(order_id: integer)
2. cancel_order(order_id: integer)
3. get_weather(city: string)
4. get_customer(customer_id: integer)
5. track_shipment(tracking_id: string)

Rules:
- Return only valid JSON.
- Never invent missing arguments.
- If a required argument is missing, use clarify.
- If no available tool matches, use no_tool.
- Preserve argument data types.
- Return exactly one tool call.

Output examples:

{"tool":"get_order","arguments":{"order_id":500}}

{"tool":"clarify","arguments":{"missing_field":"order_id"}}

{"tool":"no_tool","arguments":{}}
"""

TOOLS = [
    ("get_order", "order_id", "Retrieve order {}|Check the status of order {}|Find my order {}|Give me details of order {}|Look up purchase number {}"),
    ("cancel_order", "order_id", "Please cancel order {}|Cancel my purchase {}|I want to cancel order {}|Stop processing order {}|Revoke order {}"),
    ("get_weather", "city", "Tell me the weather in {}|How is the weather in {}?|Check the temperature in {}|Give me the forecast for {}|Is it raining in {}?"),
    ("get_customer", "customer_id", "Find customer {}|Retrieve customer details for {}|Look up customer {}|Show customer profile {}|Get information about customer {}"),
    ("track_shipment", "tracking_id", "Locate shipment {}|Track my package {}|Where is shipment {}?|Check delivery status for {}|Find parcel {}"),
]
CITIES = "Bengaluru Chennai Mumbai Delhi Pune Kolkata Jaipur Kochi London Tokyo Paris Berlin Dubai Singapore Sydney Toronto".split() + ["New York", "Seoul", "Madrid", "Rome"]
REQUESTS = {
    "order_id": "cancel my purchase|retrieve my order|check my order status|stop my order|find my purchase|look up my order|cancel the order|show my purchase details",
    "city": "check the weather|tell me the temperature|give me the weather forecast|check whether it is raining",
    "customer_id": "retrieve the customer profile|find the customer|look up customer information|fetch customer details",
    "tracking_id": "locate my package|check my delivery|find my shipment|track my parcel",
    None: "reserve a hotel room|write a Python program|translate this sentence|schedule a meeting|recommend a movie|create a powerpoint presentation|solve a mathematical equation|write a poem|open my calendar|summarize a document",
}


def training():
    rng = random.Random(42)
    rows = []

    def add(query, tool, args):
        answer = json.dumps({"tool": tool, "arguments": args})
        rows.append({"messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": query},
            {"role": "assistant", "content": answer},
        ]})

    for name, field, patterns in TOOLS:
        if field == "city":
            values = CITIES
        elif field == "tracking_id":
            values = [f"PKG{i}" for i in range(1000, 1020)]
        else:
            values = rng.sample(range(10000, 90000), 20)
        for pattern in patterns.split("|"):
            for value in values:
                add(pattern.format(value), name, {field: value})

    for field, requests in REQUESTS.items():
        for request in requests.split("|"):
            for prefix in ["Please", "Can you", "Could you", "I need you to", "Help me"]:
                add(f"{prefix} {request}", "clarify" if field else "no_tool",
                    {"missing_field": field} if field else {})
    rng.shuffle(rows)
    return rows

# Each row holds one validation prompt and two independent test prompts.
NORMAL = [
    [(9012, "Pull up order number {}"), (4321, "Any updates on order #{}?"), (7654, "Tell me what's happening with purchase {}")],
    [(8734, "I no longer want order {}. Cancel it."), (3322, "Order {} was a mistake, cancel it"), (9981, "Could you call off order number {}?")],
    [("Mysuru", "What's the forecast like in {}?"), ("Ahmedabad", "Is it sunny in {}?"), ("Vienna", "Do I need an umbrella in {}?")],
    [(6712, "Display the profile of customer {}"), (8821, "Bring up the record for customer {}"), (7631, "Customer {} — show their details")],
    [("ZX901", "Has parcel {} arrived yet?"), ("SHP777", "Where exactly is package {}?"), ("DEL456", "Check the whereabouts of parcel {}")],
]
MISSING = [
    ["I need details about an order", "What's happening with my purchase?", "Can I get an update on my order?"],
    ["I need to cancel a purchase", "I ordered something yesterday. Cancel it.", "Cancel the last order I placed"],
    ["Will it rain tomorrow?", "Is it going to be sunny today?", "Should I carry an umbrella today?"],
    ["I want to view a customer account", "Pull up the customer record", "Show me the buyer's customer profile"],
    ["Has my parcel arrived?", "When will my package arrive?", "My parcel is late. Locate it."],
]
UNSUPPORTED = [
    ["Create a new customer account", "Refund order 8876", "Delete customer 9887"],
    ["Refund my payment", "Change the address for order 1212", "Reschedule shipment ABC789"],
    ["Find nearby restaurants", "Reset my password", "Update customer 3456's phone number"],
    ["Change my email address", "Place a new order for a laptop", "Show the stock price of Apple"],
    ["Write a SQL query", "Translate hello into French", "Send an invoice to customer 3421"],
]


def evaluation(columns):
    rows = []
    def case(category, query, tool, args):
        rows.append(dict(category=category, query=query, expected=dict(tool=tool, arguments=args)))
    for i, (tool, field, _) in enumerate(TOOLS):
        for j in columns:
            value, pattern = NORMAL[i][j]
            case("normal", pattern.format(value), tool, {field: value})
            case("missing", MISSING[i][j], "clarify", {"missing_field": field})
            case("unsupported", UNSUPPORTED[i][j], "no_tool", {})
    return rows


def prepare():
    train, val, test = training(), evaluation([0]), evaluation([1, 2])
    queries = [x["messages"][1]["content"] for x in train] + [x["query"] for x in val + test]
    assert len({" ".join(q.lower().split()) for q in queries}) == len(queries) == 695
    labels = Counter(json.loads(x["messages"][2]["content"])["tool"] for x in train)
    assert labels == {**{name: 100 for name, _, _ in TOOLS}, "clarify": 100, "no_tool": 50}
    folder = Path("datasets")
    folder.mkdir(exist_ok=True)
    for name, rows in zip(["train", "validation", "test"], [train, val, test]):
        (folder / f"{name}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
        print(name, len(rows))
    return train, val, test


if __name__ == "__main__":
    prepare()
