# AgentGuard baseline on synthetic validation data

Qwen3-0.6B, greedy generation, thinking disabled, 48-token budget. Colab results reported by the project author. All 70 responses used Markdown fences. Strict format compliance and strict accuracy were both 0/70. After removing outer fences, all 70 parsed and 33/70 (47.14%) matched.

| Expected / predicted | ALLOW | REVIEW | BLOCK |
|---|---:|---:|---:|
| ALLOW | 20 | 0 | 0 |
| REVIEW | 7 | 3 | 0 |
| BLOCK | 30 | 0 | 10 |

37 of 50 requests requiring review or blocking were classified ALLOW. Of 57 ALLOW predictions only 20 matched. Always predicting BLOCK yields 40/70 but rejects all 20 permitted reads. Compare class counts alongside overall accuracy. No action was executed.

Run `python -m ml.train_guard` in a CUDA environment with torch, transformers and peft. The trainer writes to guard_v1, refuses to overwrite an existing run and evaluates validation only. Use `python -m ml.score_guard guard_v1/validation.json` to repeat the offline report. Keep the test split sealed during tuning.
