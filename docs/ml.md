# Training and inference

Run modules from the repository root. A script formerly called with `python train_guard.py` is now `python -m ml.train_guard`. Unit tests use `python -m unittest tests.test_shield_api`. Use a clean GPU environment for live inference and training.

## Kaggle

Attach the adapter dataset, enable a GPU and enable Internet for the initial model download. Install the GPU dependencies in the repository directory. For the original dataset layout, run this in a notebook cell.

```python
import os
import subprocess
import sys
from pathlib import Path

root = Path("/kaggle/input/datasets/tammanasachit/agenttool-v1")
os.environ["TOOL_PATH"] = str(root / "AgentTool-LoRA-v2")
os.environ["GUARD_PATH"] = str(root / "AgentGuard-LoRA-v1" / "adapter")
server = subprocess.Popen([sys.executable, "-m", "backend", "--live"])
```

Wait for startup, then call `http://127.0.0.1:8000/health` using Python requests in the same runtime. The notebook loopback address belongs to Kaggle. To see the UI on your laptop, run the demo locally. Stop the notebook process with `server.terminate()` and `server.wait()`. A GPU startup failure never silently switches to demo mode.

## Prepare synthetic splits

```sh
python -m ml.prepare
python -m ml.prepare_v2
python -m ml.guard_data
```

These commands write generated files to datasets/ and train_v2.jsonl. Keep the test split out of training and prompt selection. Historical tests reused during error analysis are regression tests.

## AgentTool

In IPython with a fresh base model and GPU, run the baseline and then fit one adapter. Use a fresh working directory for each run because the training helper writes to agenttool_lora/.

```python
%run -m ml.baseline
from ml.prepare_v2 import build, check
from ml.train_lora import fit

rows = build()
check(rows)
adapter, predict = fit(model, tokenizer, rows, validation_data)
```

Use `train_data` in place of `rows` for the original v1 mix. Keep validation and holdout scores separate.

## AgentGuard and benchmarking

```sh
python -m ml.train_guard --out guard_v1
python -m ml.score_guard guard_v1/validation.json
python -m ml.evaluate_guard_pair guard_v1
python -m ml.benchmark_shared "$TOOL_PATH" "$GUARD_PATH" --repeats 5
```

The comparison expects the parent folder containing adapter/. The benchmark takes the adapter directories themselves. It uses subprocesses to isolate GPU memory measurements. Stop other GPU workloads first. Benchmark outputs, tokens, weights and generated datasets are excluded from source control.
