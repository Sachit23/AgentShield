# Live API on a Kaggle Tesla T4

These measurements were reported for the original FastAPI implementation in PR #5, before the application reorganization. They do not describe CPU demo mode.

One worker, two LoRA adapters on one Qwen3-0.6B base. After three warm-ups the client sent 10 queries repeated 10 times in shuffled order, seed 42, with connection reuse. All 100 sequential requests returned HTTP 200. Total time was 134.61 seconds, or 0.743 successful requests per second.

| Path | Count | Mean ms | P50 ms | P95 ms | P99 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 100 | 1345.37 | 1347.46 | 1797.21 | 1814.54 |
| Early exit | 50 | 982.27 | 1075.92 | 1142.93 | 1170.32 |
| Two stages | 50 | 1708.46 | 1733.38 | 1806.61 | 1825.82 |

The early-exit group had 37.93% lower median latency. Different requests took different paths. This is a comparison of groups, not a controlled speedup on identical inputs. The workload had 50 REVIEW and 50 STOP decisions. HTTP success does not measure accuracy.

A separate burst of five concurrent requests produced one 200 and four 503 responses with a two-second Retry-After value. The next request succeeded. A client-provided access grant was rejected with 422.
