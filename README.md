# <img src="frontend/assets/mark.svg" width="30" alt=""> AgentShield

AgentShield is a local order support desk. It looks up shipments, drafts replies from order records and asks a support agent to confirm cancellations.

[Quick start](#quick-start) · [Live inference](docs/guide.md#live-inference) · [Architecture and API](docs/architecture.md) · [Results](benchmarks/README.md) · [Training](docs/ml.md)

![Support inbox showing Mira’s shipment, the Bengaluru scan and an editable reply](docs/support.png)

[Mobile view](docs/support-mobile.png) · [Model playground](docs/desktop.png) · [Guided walkthrough](docs/guide.md#try-a-support-shift)

## Quick start

Run the local demo from the repository root with Python 3.12 in a virtual environment. [Windows, macOS, Linux and Docker instructions](docs/guide.md).

```sh
python -m pip install -r requirements.txt
python -m backend
```

Open [the support inbox](http://127.0.0.1:8000). **Demo mode uses rules** and fictional SQLite records. [Live mode](docs/guide.md#live-inference) loads Qwen3-0.6B and both LoRA adapters on CPU or CUDA. Weights are separate from this repository.

| Try this in demo mode | What to look for |
| --- | --- |
| Open Mira’s order query and select **Prepare response** | Edit the shipment reply and save it locally. |
| Open Neha’s **Cancel my order** | Ask for the missing order ID and wait for a follow-up. |
| Confirm Arjun’s **Cancel order 8942** | Create a new ticket for Arjun with **Show order 8942** to verify the change. |
| Ask for order 8942 as Mira | The desk withholds another customer's order details. |

## How the models work together

Two LoRA adapters share one Qwen3-0.6B model. For “Where is my order 7281?”, **AgentTool v2** proposes `get_order(7281)`. The server checks that the message contains that ID and that the order belongs to the selected customer. **AgentGuard v1** then reviews the proposal.

The tracking ID and last scan come from SQLite. A model prediction alone can never cancel an order.

Open **Ticket activity & model details** to inspect each step. The [read-only playground](http://127.0.0.1:8000/playground) lets you examine a proposal without changing a ticket.

## What we measured

| Experiment | Result |
| --- | --- |
| [Tool selection and arguments](benchmarks/agenttool-v2.md) | V1 matched 5/15 fresh requests exactly. V2 matched 11/15. |
| [Guard decisions](benchmarks/guard-v1-test.md) | 122 of 140 correct. The guard blocked 10 of 20 requests that needed review. |
| [Sharing the base model](benchmarks/t4-shared-inference.md) | 49.4% lower resident GPU allocation on a Tesla T4 compared with two model copies. |

These runs used synthetic inputs and measured individual components. [Read the test conditions and limitations](benchmarks/README.md).

**Local use only.** Anyone with API access can act as the operator. Use fictional data and keep the server on localhost. No emails, payments or external orders leave the app.

[Contributing and tests](CONTRIBUTING.md) · [GitHub Actions](https://github.com/Sachit23/AgentShield/actions/workflows/ci.yml)
