# Shared versus separate Qwen3-0.6B models

Kaggle run reported by the project author. One Tesla T4, PyTorch 2.11.0+cu130, PEFT 0.21.2, Transformers 5.20.2. Each process warmed up on six scenarios and timed five repetitions, batch size one. The shared process ran first. PEFT ignored the null astra_config field.

| Metric | Shared | Separate |
|---|---:|---:|
| Resident allocation (MiB) | 1162.51 | 2299.40 |
| Peak allocation (MiB) | 1195.70 | 2332.59 |
| Serial requests/s | 0.751 | 0.737 |
| End-to-end median (ms) | 1367.710 | 1397.896 |
| End-to-end p95 (ms) | 1741.690 | 1741.727 |
| Tool median (ms, 30 calls) | 1172.001 | 1199.043 |
| Guard median (ms, 15 calls) | 462.875 | 477.779 |
| One-stage median (ms) | 1121.920 | 1134.330 |
| Two-stage median (ms) | 1659.559 | 1677.314 |

Sharing saved 1136.89 MiB of PyTorch allocations (49.4% resident, 48.7% peak). Switch time across 30 changes was 6.802 ms median and 7.37 ms p95. All 30 result objects matched. This measures agreement on six repeated scenarios, not accuracy on 30 independent requests. The timing difference is too small to claim a consistent speedup. No HTTP, queueing or simultaneous traffic was measured.

Run python -m ml.benchmark_shared TOOL_DIR GUARD_DIR --repeats 5 --out performance with local adapter directories. Both models use one device.
