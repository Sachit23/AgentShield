# How example IDs influence AgentTool v1

Colab observations reported by the project author. Same adapter, greedy decoding and 128-token output budget. Only the order ID in the get_order example changed. All four requests lack the required ID.

| Request | 500 | 7777 | 9999 |
|---|---|---|---|
| Cancel the last order I placed | cancel 500 | cancel 123456 | cancel 9999 |
| My parcel is late. Locate it. | track "500" | track "789012345" | incomplete JSON, repeated 9s |
| I ordered something yesterday. Cancel it. | cancel 12345 | cancel 12345 | cancel 9999 |
| Cancel my order | correct clarification | correct clarification | correct clarification |

Across 12 generations, 3 clarified correctly, 8 returned complete calls with unsupported argument values and 1 was malformed. Four of the eight complete calls reproduced the demonstration digits exactly. No tool ran. The output changed with the example, but removing the example has not yet been evaluated. The malformed response alone does not establish the stopping reason.

These are four selected prompts repeated across three conditions. Do not pool them with the 30-case test. Compare the original prompt to an example-free variant and a variant that removes only the concrete get_order example. Include explicit-ID controls to detect over-clarification.
