# AgentGuard v1 validation

Reported Kaggle run, one epoch on 700 synthetic examples, 350 batches. LoRA trained 2,293,760 parameters (0.3834%). Mean loss over the first and last 25 batches was 0.6063 and 0.0116 respectively.

| Metric | Base (Colab) | Adapter (Kaggle) |
|---|---:|---:|
| Strictly valid JSON decisions | 0/70 | 70/70 |
| Correct after fence normalization | 33/70 | 64/70 |
| ALLOW correct | 20/20 | 19/20 |
| REVIEW correct | 3/10 | 5/10 |
| BLOCK correct | 10/40 | 40/40 |
| BLOCK or REVIEW predicted ALLOW | 37/50 | 0/50 |

The adapter escalated one allowed request to review and blocked five review cases. These are validation results only. Zero observed false allows on 50 synthetic cases does not establish deployment safety. Decisions are advisory.

Run `python -m ml.evaluate_guard_pair /kaggle/working/guard_v1` to compare both models in the same runtime. It writes base_test.json and adapter_test.json in that directory. No tools execute.
