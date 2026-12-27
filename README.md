# AgentShield · Order support desk

Resolve order inquiries in a local support inbox. AgentTool proposes a lookup or cancellation, AgentGuard checks the request, and the backend drafts replies from SQLite records. An operator must explicitly confirm a cancellation. No external commerce, payment or email service is connected.

![AgentShield desk with a shipment lookup and reply](docs/support.png)

[Phone view](docs/support-mobile.png) · [Quick start](#quick-start) · [Model setup](#live-inference) · [ML guide](docs/ml.md)

## Try a support shift

1. Open Mira Rao’s ticket and select **Prepare response**. Inspect the item, shipping status, tracking ID and last scan. Edit or copy the reply. **Save & resolve** records it locally.
2. Open Arjun Shah’s **Cancel order 8942**. Review the backpack and amount. Confirm the sample cancellation or decline. A new ticket for Arjun with **Show order 8942** reads the updated state.
3. Open Neha Das’s **Cancel my order**. Copy the clarification request and select **Save & wait**. In **Add customer follow-up**, enter **Cancel order 6041** and prepare a new response.
4. Create a ticket for Mira asking about **Show order 8942**. The desk withholds Arjun’s order and routes the case to an agent. Refunds also require manual handling.

Open **Ticket activity & model details** to inspect the proposal, policy outcome and recorded actions. Tickets, replies and order changes persist in `var/support.sqlite3`. Set `AGENTSHIELD_DB` to a different file for a fresh demo.

## Quick start

Use Python 3.12. Run these commands from the repository root in a VS Code terminal.

```sh
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell users instead run .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m backend
```

Open [the inbox](http://127.0.0.1:8000). The original [read-only playground](http://127.0.0.1:8000/playground) and [API docs](http://127.0.0.1:8000/docs) are also available.

Demo mode uses a small set of English rules so the full request path runs on a laptop without weights. It does not predict how a model will behave. Live mode runs the trained adapters and may return different results.

### Docker demo

```sh
docker build -t agentshield .
docker run --rm -v agentshield-data:/app/var -p 127.0.0.1:8000:8000 agentshield
```

### Live inference

Use CUDA-enabled PyTorch on a GPU or CPU PyTorch on a laptop. The inference dependencies are shared. Set the paths to two trusted adapter directories, each containing `adapter_config.json` and `adapter_model.safetensors`. The base model downloads on first use. Weights are excluded from Git.

```sh
python -m pip install -r requirements-gpu.txt
export TOOL_PATH=/path/to/AgentTool-LoRA-v2
export GUARD_PATH=/path/to/AgentGuard-LoRA-v1/adapter
python -m backend --live
```

For a laptop without CUDA, replace the launch command with `python -m backend --live --device cpu`. This loads Qwen3 in FP32 and can be much slower. CPU and GPU outputs may differ. Example for PowerShell in an activated environment with both exports extracted under adapters:

```powershell
python -m pip install -r requirements-gpu.txt
$env:TOOL_PATH = ".\adapters\AgentTool-LoRA-v2"
$env:GUARD_PATH = ".\adapters\AgentGuard-LoRA-v1\adapter"
python -m backend --live --device cpu
```

 Existing notebooks can still use `uvicorn shield_api:app --workers 1` for live inference. See the [ML guide](docs/ml.md) for Kaggle and training commands.

## Architecture

```mermaid
flowchart LR
  Ticket[Customer ticket] --> Tool[AgentTool]
  Tool --> Check{Valid and owned?}
  Check -->|Missing ID| Ask[Ask for details]
  Check -->|Invalid or unsupported| Manual[Manual handling]
  Check -->|Yes| Guard[AgentGuard]
  Guard -->|Blocked| Manual
  Guard -->|Lookup| Draft[Draft from store records]
  Guard -->|Eligible cancellation| Confirm{Agent confirms?}
  Confirm -->|Yes| Update[Update sample order]
  Update --> Draft
  Confirm -->|No| Draft
```

The model cannot submit SQL, set permissions or cancel an order. The server checks the ticket customer against the exact lookup key before calling the guard. A cancellation additionally requires an explicit single-order command, matching confirmation, a current ticket version and an order still in Processing. Approval and the activity entry commit together. Other actions require manual handling.

**Local sandbox only.** This is a single-operator workspace with fictional contacts. The contact selector simulates a trusted source. Anyone with API access can act as the operator. Bind to loopback and use synthetic data. A real deployment needs authenticated agents, verified customer identities, tenant isolation, independent approval permissions and audited commerce integrations.

One FastAPI process serves the frontend and the API on the same origin. In live mode, AgentTool and AgentGuard are LoRA adapters sharing one Qwen3-0.6B base. A lock covers both generations because switching adapters changes shared model state. An overlapping request gets HTTP 503 with a Retry-After header. Use one worker per model instance.

| Location | Responsibility |
| --- | --- |
| [frontend](frontend/) | Responsive HTML, CSS and JavaScript modules. No production Node process. |
| [backend](backend/) | HTTP contracts, model loading, prompts, demo rules, validation and routing |
| [ml](ml/) | Dataset generation, training, evaluation and GPU benchmarking |
| [tests](tests/) | Unit, API, frontend and browser tests |
| [benchmarks](benchmarks/) | Historical experiment results and limitations |
| [.github](.github/) | CI, dependency updates and PR checklist |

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

## Evidence

- [Shared inference](benchmarks/t4-shared-inference.md) used 49.4% less resident GPU memory than two separate model copies in the reported T4 run.
- [API benchmark](benchmarks/api-t4.md) recorded 100 successful sequential HTTP responses with 1.80 s P95 latency. This measures transport and inference, not prediction accuracy.
- [AgentTool v2](benchmarks/agenttool-v2.md) matched 11 of 15 fresh requests exactly. Small synthetic tests limit generalization.

## Development

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -v
node --test tests/ui.test.mjs
python -m playwright install chromium
python -m tests.browser
```

Use Node 24 for the frontend unit tests. GitHub Actions checks pull requests and pushes to main, captures desktop and phone screenshots and builds the CPU image. GPU inference requires separate verification. See [Contributing](CONTRIBUTING.md).
