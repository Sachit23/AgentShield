# AgentTool v1 prompt controls

Reported Colab run of prompt_controls.py. Four prompts lacking IDs were paired with four supplied-ID controls. All eight requests were reused across conditions.

| Variant | Correct clarification | Correct supplied ID call | Exact |
|---|---:|---:|---:|
| Original | 1/4 | 4/4 | 5/8 |
| Remove get_order demonstration | 2/4 | 4/4 | 6/8 |
| Remove every demonstration | 0/4 | 3/4 | 3/8 |

Removing the concrete example fixed one cancellation but left fabricated order 1 and tracking ID XXXXXX. Removing all demonstrations also broke the supplied tracking response structure. The small selected sample cannot establish the best general prompt. Removing the whole get_order demonstration changes more than its numeric value.

For the next data experiment, hold the prompt and LoRA settings fixed. Never execute a proposed cancellation based solely on a model prediction.
