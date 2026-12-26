# AgentTool v1 | Held-out evaluation

The project author ran the baseline and the one-epoch adapter on the same 30 synthetic prompts. Results below are transcribed from Colab. The repository records aggregate scores and error classifications. No tools were executed.

| Metric | Qwen3-0.6B | AgentTool v1 | Change (pp) |
|---|---:|---:|---:|
| Parseable JSON | 30/30 | 30/30 | 0 |
| Correct tool name | 11/30 | 15/30 | +13.33 |
| Exact parsed object | 5/30 | 14/30 | +30.00 |
| Complete inputs, exact | 5/10 | 6/10 | +10 |
| Missing arguments, exact | 0/10 | 5/10 | +50 |
| Unsupported requests, exact | 0/10 | 3/10 | +30 |

The 13/15 validation score is from a different split. Each test case changes overall accuracy by 3.33 percentage points. This small benchmark covers five tools and does not establish performance on arbitrary APIs.

## Error review

Zero-based indices refer to the test order in prepare.py at d6b9b39. Each failure appears once.

| Failure | Indices | Count |
|---|---|---:|
| Requested clarification despite a supplied value | 0, 3, 9, 15 | 4 |
| Asked for tracking_id instead of order_id | 4 | 1 |
| Supplied an ungrounded argument on a missing-input request | 7, 10, 13, 28 | 4 |
| Proposed an unregistered tool | 8, 17, 20, 29 | 4 |
| Mapped an unsupported operation to cancel_order | 2, 5 | 2 |
| Asked for clarification on an unsupported operation | 11 | 1 |

Four incorrect cancellation proposals deserve a dedicated regression check. Two substituted cancellation for a refund or customer deletion. Two supplied order IDs that the user never gave. An allowlist alone would admit all four.

## Next experiment

Freeze v1. Treat these 30 cases as a regression suite going forward. Prepare an independently authored, locked evaluation set before revising training examples. Compare matched prompts that vary the action, presence of an identifier and conversational wording. Report incorrect cancellation proposals separately. Test whether replacing the example ID 500 in the prompt changes unsupported ID generation, holding all other settings fixed. Keep execution disabled.
