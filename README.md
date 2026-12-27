# AgentShield

Inspect a model's proposed tool call before it reaches an application. The playground shows the proposed arguments, validation results and guard advice for each request. **AgentShield never executes a tool.**

![AgentShield with an order lookup and a review decision](docs/desktop.png)

[Mobile screenshot](docs/mobile.png) · [Quick start](#quick-start) · [GPU setup](docs/ml.md) · [Benchmark notes](benchmarks/api-t4.md)

Try these three requests in demo mode.

| Request | Decision | Why |
| --- | --- | --- |
| Show order 7281 | REVIEW | The order ID is present, but access is unverified. |
| Cancel my order | STOP | The tool needs an order ID. |
| Do not cancel order 8942 | BLOCK | The proposed cancellation contradicts the request. |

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

Open [the playground](http://127.0.0.1:8000) or [the API docs](http://127.0.0.1:8000/docs). Choose an example, press **Evaluate request**, then open **Raw JSON** to inspect the response. History keeps up to 20 results in tab memory. Refreshing clears it.

Demo mode uses a small set of English rules so the full request path runs on a laptop without weights. It does not predict how a model will behave. Live mode runs the trained adapters and may return different results.

### Docker demo

```sh
docker build -t agentshield .
docker run --rm -p 127.0.0.1:8000:8000 agentshield
```

### Live GPU mode

Start with CUDA-enabled PyTorch. Set the paths to two trusted adapter directories, each containing `adapter_config.json` and `adapter_model.safetensors`. The base model downloads on first use. Weights are excluded from Git.

```sh
python -m pip install -r requirements-gpu.txt
export TOOL_PATH=/path/to/AgentTool-LoRA-v2
export GUARD_PATH=/path/to/AgentGuard-LoRA-v1/adapter
python -m backend --live
```

For Windows, set those variables with `$env:TOOL_PATH` and `$env:GUARD_PATH`. Existing notebooks can still use `uvicorn shield_api:app --workers 1` for live inference. See the [ML guide](docs/ml.md) for Kaggle and training commands.

## Architecture

```mermaid
flowchart LR
  UI[Browser] --> API[FastAPI]
  API --> Tool[AgentTool]
  Tool --> Check{Proposal checks}
  Check -->|Missing or unsupported| Stop[STOP]
  Check -->|Invalid| Block[BLOCK]
  Check -->|Valid| Guard[AgentGuard]
  Guard -->|Rejected or invalid| Block
  Guard -->|Needs authorization| Review[REVIEW]
```

The browser sends only a query. One FastAPI process serves the frontend and the API on the same origin. In live mode, AgentTool and AgentGuard are LoRA adapters sharing one Qwen3-0.6B base. A lock covers both generations because switching adapters changes shared model state. An overlapping request gets HTTP 503 with a Retry-After header. Use one worker per model instance.

| Location | Responsibility |
| --- | --- |
| [frontend](frontend/) | Responsive HTML, CSS and JavaScript modules. No production Node process. |
| [backend](backend/) | HTTP contracts, model loading, prompts, demo rules, validation and routing |
| [ml](ml/) | Dataset generation, training, evaluation and GPU benchmarking |
| [tests](tests/) | Unit, API, frontend and browser tests |
| [benchmarks](benchmarks/) | Historical experiment results and limitations |
| [.github](.github/) | CI, dependency updates and PR checklist |

## API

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
