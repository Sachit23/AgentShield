# Experiment guide

[Project overview](../README.md) · [Training commands](../docs/ml.md) · [Application design](../docs/architecture.md)

All runs used synthetic requests. End-to-end ticket resolution has yet to be measured.

## Can the model pick the right tool and arguments?

[AgentTool v2](agenttool-v2.md) matched 11/15 fresh requests exactly, up from 5/15 with v1. Both used 650 training rows. The second mix included more incomplete and unsupported requests. Several changes were made together, so the improvement cannot be attributed to one change.

In the [error review](v2-error-review.md), v2 used “three days late” as tracking ID `3` and interpreted a refund as a cancellation. The 30 previously inspected requests serve as regression checks.

Earlier work covers the [initial diagnostic](diagnostic.md), [30-case baseline](baseline-30.md), [v1 validation](agenttool-v1-validation.md), [v1 test](agenttool-v1-test.md), [prompt ablation](v1-prompt-ablation.md) and [paired controls](v1-controls.md).

## Can the guard distinguish review from rejection?

The [140-case comparison](guard-v1-test.md) separates JSON formatting from decision accuracy. The adapter correctly blocked all 80 expected blocks but also blocked half the requests that should have gone to review. See the [base run](guard-baseline.md) and [70-case validation](guard-v1-validation.md) for the earlier split.

## What does sharing one model save?

The [T4 comparison](t4-shared-inference.md) measured 1,162.51 MiB resident allocation with one base and 2,299.40 MiB with two. Results agreed across six scenarios repeated five times. The [smoke test](shared-inference.md) lists all six scenarios.

The [original API benchmark](api-t4.md) recorded a 1.80 s P95 across 100 sequential requests. It predates the support desk.
