# AgentTool v2 | Matched-size data experiment

Results reported from Colab. Each run used 650 synthetic training records, Qwen3-0.6B, one epoch, 325 batches, rank 8 and 2,293,760 trainable parameters (0.3834%). The v2 mix changed from 500/100/50 to 250/250/150 complete, missing and unsupported requests. Wording, ID placement and negative examples changed together. This comparison cannot isolate the effect of any one change.

| Split and adapter | Tool name | Exact | Complete | Missing | Unsupported |
|---|---:|---:|---:|---:|---:|
| Validation v1 | 13/15 | 13/15 | 5/5 | 4/5 | 4/5 |
| Validation v2 | 15/15 | 15/15 | 5/5 | 5/5 | 5/5 |
| Fresh v1 | 7/15 | 5/15 | 4/5 | 1/5 | 0/5 |
| Fresh v2 | 11/15 | 11/15 | 5/5 | 3/5 | 3/5 |
| Regression v1 | 15/30 | 14/30 | 6/10 | 5/10 | 3/10 |
| Regression v2 | 26/30 | 26/30 | 7/10 | 9/10 | 10/10 |

All responses parsed as JSON. The three category columns count exact matches. Both comparisons gained 40 percentage points. The fresh set is small (one case changes accuracy by 6.67 points). The regression set informed v2 design. Do not use it as independent evidence of deployment performance. Counts alone cannot identify individual regressions.

V2 mean training losses by successive 25-batch windows:

    0.4610 0.0984 0.0720 0.0393 0.0381 0.0241 0.0237
    0.0222 0.0138 0.0124 0.0136 0.0059 0.0066

Keep v2 frozen for review. No tool execution was evaluated.
