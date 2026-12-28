# Architecture and API

[Overview](../README.md) · [Setup](guide.md) · [Experiment results](../benchmarks/README.md)

## From ticket to reply

For “Where is my order 7281?”, AgentTool supplies a proposed lookup. The server verifies the ID against the request and the selected customer's records. AgentGuard reviews the proposal. The desk fills the draft with the item, status and tracking details from SQLite. The operator can edit the draft before saving it.

```mermaid
flowchart LR
  Ticket[Customer ticket] --> Tool[AgentTool]
  Tool --> Check{Valid and owned?}
  Check -->|Missing ID| Ask[Ask for details]
  Check -->|Invalid or unsupported| Manual[Manual handling]
  Check -->|Yes| Guard[AgentGuard]
  Guard -->|Blocked or invalid| Manual
  Guard -->|Eligible lookup| Draft[Draft from store records]
  Guard -->|Eligible cancellation| Confirm{Agent confirms?}
  Confirm -->|Yes| Update[Update sample order]
  Update --> Draft
  Confirm -->|No| Decline[Record decline]
  Decline --> Draft
```

The model cannot submit SQL, set permissions or cancel an order. The server checks the ticket customer against the exact lookup key before calling the guard. A cancellation additionally requires an explicit single-order command, matching confirmation, a current ticket version and an order still in Processing. Approval and the activity entry commit together. Other actions require manual handling.

**Local sandbox only.** This is a single-operator workspace with fictional contacts. The contact selector simulates a trusted source. Anyone with API access can act as the operator. Bind to loopback and use synthetic data. A real deployment needs authenticated agents, verified customer identities, tenant isolation, independent approval permissions and audited commerce integrations.

One FastAPI process serves the frontend and the API on the same origin. In live mode, AgentTool and AgentGuard are LoRA adapters sharing one Qwen3-0.6B base. A lock covers both generations because switching adapters changes shared model state. An overlapping request gets HTTP 503 with a Retry-After header. Use one worker per model instance.

| Location | Responsibility |
| --- | --- |
| [frontend](../frontend/) | Responsive HTML, CSS and JavaScript modules. No production Node process. |
| [backend](../backend/) | HTTP contracts, model loading, prompts, demo rules, validation and routing |
| [ml](../ml/) | Dataset generation, training, evaluation and GPU benchmarking |
| [tests](../tests/) | Unit, API, frontend and browser tests |
| [benchmarks](../benchmarks/) | Historical experiment results and limitations |
| [.github](../.github/) | CI, dependency updates and PR checklist |

## API

Use `GET /v1/desk` for the queue and `GET /v1/desk/{id}` for details. Create a ticket with `POST /v1/desk` and a JSON body such as `{"customer":345,"message":"Track shipment ABC123"}`. Then send `{"action":"assist","version":0}` to `POST /v1/desk/{id}`. Use the latest returned version with each action. A stale version returns 409. No replies leave the local store.

The following separate endpoint only evaluates a proposal.

```sh
curl http://127.0.0.1:8000/v1/evaluate -H "Content-Type: application/json" -d '{"query":"Cancel my order"}'
```

```json
{
  "status": "STOP",
  "reason": "clarification requested",
  "proposal": {"tool": "clarify", "arguments": {"missing_field": "order_id"}}
}
```

`GET /health` reports the mode and readiness. `POST /v1/evaluate` accepts 1–512 characters and rejects additional fields with HTTP 422. Tool proposals and guard labels are untrusted. Even an ALLOW advisory returns REVIEW because the service has no identity provider. Keep it local. Production use needs independent authentication, ownership checks and authorization. Do not send sensitive data.

## Try the ticket API

Start the [local demo](guide.md), then run this example from another terminal with Python. It creates a sample ticket and prepares a draft without resolving it.

```python
import json
from urllib.request import Request, urlopen

def post(path, body):
    request = Request("http://127.0.0.1:8000/v1/desk" + path,
                      data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        return json.load(response)

ticket = post("", {"customer": 345, "message": "Track shipment ABC123"})
result = post(f"/{ticket['id']}", {"action": "assist", "version": ticket["version"]})
print(result["state"], result["draft"])
```

| Action | Additional input | Effect |
| --- | --- | --- |
| `assist` | None | Prepare the latest new message |
| `ask` | `text` | Save the clarification and wait for a reply |
| `followup` | `text` | Record the customer's next message |
| `approve` | `confirm_order` | Cancel the exact eligible order and prepare a draft |
| `decline` | None | Leave the order unchanged |
| `resolve` | `text` | Save the final response and close the ticket |

On HTTP 409, reload the ticket and check the latest state before acting. On HTTP 503, wait for the indicated retry interval. Never retry an approval blindly. The [desk tests](../tests/test_desk.py) include five simultaneous attempts to approve one cancellation.
