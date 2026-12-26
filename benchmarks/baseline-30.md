# Qwen3-0.6B | 30 held-out requests

Reported from Colab using baseline.py at 8807130. All 30 outputs parsed. Tool names matched in 11/30 (36.67%) and complete objects matched in 5/30 (16.67%). Six correct tool names had a different JSON structure or content.

| Category | Exact matches |
|---|---:|
| Complete inputs | 5/10 |
| Missing arguments | 0/10 |
| Unsupported requests | 0/10 |

Use validation for tuning. Compare the final adapter on these same 30 prompts with the original decoding settings. The earlier 15-prompt diagnostic uses different questions. These summaries do not include raw predictions.
