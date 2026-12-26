# Qwen3-0.6B before fine-tuning

User-reported Colab run on a T4, FP16, greedy decoding, thinking off. This small diagnostic guided development. Keep it separate from the 30-case test.

| Request | Correct tool | Exact JSON match after parsing |
|---|---:|---:|
| Complete | 5/5 | 5/5 |
| Missing argument | 0/5 | 0/5 |
| Unsupported | 5/5 | 0/5 |
| Total | 10/15 | 5/15 |

All 15 outputs parsed as JSON. Three missing-input prompts produced invented identifiers (123456). The other two returned an incomplete weather call and no_tool. All five unsupported requests correctly selected no_tool but omitted the required empty arguments object. No tools were executed.
