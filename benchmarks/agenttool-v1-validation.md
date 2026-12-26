# AgentTool v1 validation

Colab run reported by the project author using train_lora.py (9457972). Qwen3-0.6B, 650 examples, one epoch, 325 batches. LoRA rank 8, alpha 16, dropout 0.05, learning rate 0.0001. Trainable parameters 2,293,760 of 598,343,680 (0.3834%).

| Validation metric | Correct |
|---|---:|
| Parseable JSON | 15/15 |
| Tool name | 13/15 |
| Exact match | 13/15 |
| Complete inputs (exact) | 5/5 |
| Missing arguments (exact) | 4/5 |
| Unsupported requests (exact) | 4/5 |

Training loss averaged over successive groups of 25 batches, in order:

    0.2542 0.0384 0.0267 0.0123 0.0073 0.0075 0.0071
    0.0053 0.0120 0.0012 0.0010 0.0008 0.0007

The low training loss may reflect repeated templates. This validation set differs from the 30-case baseline. Evaluate the frozen v1 adapter on the same 30 requests before reporting a performance change.
