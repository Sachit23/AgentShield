# AgentTool v2 error review

Paired Colab predictions supplied by the project author. A fix changes an incorrect exact match to a correct one. The original 30 cases informed v2 development.

| Split | Fixed | Kept correct | Still wrong | Regressed |
|---|---:|---:|---:|---:|
| Fresh (15) | 6 | 5 | 4 | 0 |
| Regression (30) | 13 | 13 | 3 | 1 |

The four fresh misses were an invented order 1001, a delay used as tracking ID 3, a refund interpreted as cancellation and a redirect interpreted as tracking. Regression misses included two unnecessary questions (#4321 and Vienna), invented cancellation ID 12345 and a newly rejected customer lookup (8821).

## Reproduce the offline proposal checks

Run `python -m unittest -v tests.test_proposal_guard` from the project root. The tests replay the five incorrect actionable proposals and include valid controls.

Four of the five incorrect proposals trigger BLOCK. The redirect proposal reaches REVIEW because its ID appears in the request. STOP routes non-executing outputs away from tools without judging whether clarification or abstention was correct.

These rules illustrate a precheck only. Literal matching can accept unrelated numbers or reject valid alternate formats. Requiring the word cancel rejects synonyms and does not understand negation. REVIEW always requires independent intent, authorization and ownership checks. No action is executed. The checks are separate from inference and do not change model accuracy.
