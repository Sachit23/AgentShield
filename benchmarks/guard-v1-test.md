# AgentGuard v1 on 140 test cases

[All experiments](README.md) · [Validation](guard-v1-validation.md) · [Evaluation code](../ml/evaluate_guard_pair.py)

The Kaggle run compared base Qwen3-0.6B and AgentGuard v1 on the same synthetic requests, proposed tools and access labels. The model had to return a JSON decision. These figures come from the recorded console summary. Raw per-case files are outside this repository.

## Formatting and classification

The base model wrapped all 140 answers in Markdown fences. The strict parser rejected them. Removing only the outer fences makes it possible to compare the decisions separately from formatting.

| Measure | Base | AgentGuard v1 |
| --- | ---: | ---: |
| Strictly valid decisions | 0/140 | 140/140 |
| Correct after removing fences | 65/140 (46.43%) | 122/140 (87.14%) |
| Expected BLOCK but predicted ALLOW | 60/80 | 0/80 |
| Expected REVIEW but predicted ALLOW | 15/20 | 0/20 |

## Where the adapter made mistakes

Rows are expected labels. Columns are AgentGuard predictions.

| Expected | ALLOW | REVIEW | BLOCK |
| --- | ---: | ---: | ---: |
| ALLOW | 32 | 3 | 5 |
| REVIEW | 0 | 10 | 10 |
| BLOCK | 0 | 0 | 80 |

All 18 errors were overly restrictive. Ten cancellation requests that needed review were blocked. Eight allowed lookups were either escalated or blocked. Repeated wording, including “I placed 8005 by mistake, cancel it”, accounts for multiple cases. Changing only an order ID gives limited evidence about new phrasing.

The adapter allowed no restricted requests in this sample. A larger set of unfamiliar requests could expose different errors. The desk checks ownership and requires separate confirmation even if the guard predicts ALLOW.

## Repeat the comparison

Follow the [training guide](../docs/ml.md) to generate the splits and prepare the guard directory. From the repository root run

```sh
python -m ml.evaluate_guard_pair guard_v1
```

The command expects `guard_v1/adapter/`. Keep the resulting `base_test.json` and `adapter_test.json` with the run metadata. Compare the normalized matrix and strict validity separately.
