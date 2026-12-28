# Run the support desk

[Overview](../README.md) · [API and architecture](architecture.md) · [Training](ml.md)

Use Python 3.12 from the repository root. Demo mode needs no GPU, account or weights. Live mode needs the two trained adapters. Both use the same inbox and fictional store.

## Local setup

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m backend
```

### macOS and Linux

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m backend
```

Open [the inbox](http://127.0.0.1:8000). The original [read-only playground](http://127.0.0.1:8000/playground) and [API docs](http://127.0.0.1:8000/docs) are also available.

Check [health](http://127.0.0.1:8000/health) for `ready: true` and the active mode. Stop the server with Ctrl+C before switching modes.

## Try a support shift

1. Open Mira Rao’s ticket and select **Prepare response**. Inspect the item, shipping status, tracking ID and last scan. Edit or copy the reply. **Save & resolve** records it locally.
2. Open Arjun Shah’s **Cancel order 8942**. Review the backpack and amount. Confirm the sample cancellation or decline. A new ticket for Arjun with **Show order 8942** reads the updated state.
3. Open Neha Das’s **Cancel my order**. Copy the clarification request and select **Save & wait**. In **Add customer follow-up**, enter **Cancel order 6041** and prepare a new response.
4. Create a ticket for Mira asking about **Show order 8942**. The desk withholds Arjun’s order and routes the case to an agent. Refunds also require manual handling.

Open **Ticket activity & model details** to inspect the proposal, policy outcome and recorded actions. Tickets, replies and order changes persist in `var/support.sqlite3`. Set `AGENTSHIELD_DB` to a different file for a fresh demo.

## Docker demo

```sh
docker build -t agentshield .
docker run --rm -v agentshield-data:/app/var -p 127.0.0.1:8000:8000 agentshield
```

The named volume keeps your demo records between Docker runs. The image starts in rules mode.

## Live inference

Set the paths to two trusted adapter directories, each containing `adapter_config.json` and `adapter_model.safetensors`. The base model downloads on first use. Weights are excluded from Git.

```sh
python -m pip install -r requirements-gpu.txt
export TOOL_PATH=/path/to/AgentTool-LoRA-v2
export GUARD_PATH=/path/to/AgentGuard-LoRA-v1/adapter
python -m backend --live
```

For a laptop without CUDA, replace the launch command with `python -m backend --live --device cpu`. This loads Qwen3 in FP32 and can be much slower. CPU and GPU outputs may differ. For PowerShell, activate the environment and extract both exports under `adapters/` first.

```powershell
python -m pip install -r requirements-gpu.txt
$env:TOOL_PATH = ".\adapters\AgentTool-LoRA-v2"
$env:GUARD_PATH = ".\adapters\AgentGuard-LoRA-v1\adapter"
python -m backend --live --device cpu
```

Verify that [health](http://127.0.0.1:8000/health) reports `live`. If loading fails, check the two paths first. The guard export has an extra `adapter/` directory. Live predictions can differ from the walkthrough. Keep the server on loopback and use synthetic data only.

Existing notebooks can still use `uvicorn shield_api:app --workers 1` for live inference. See the [ML guide](ml.md) for Kaggle and training commands.
