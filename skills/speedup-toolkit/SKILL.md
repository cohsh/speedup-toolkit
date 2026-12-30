---
name: speedup-toolkit
description: Locate performance bottlenecks in scientific software, propose focused source changes, benchmark baseline and candidate builds, and decide which changes merit confirmation. Use for automated optimization, performance regressions or replaying measurement records.
---

# Optimize scientific software

## Establish a comparison

Choose the real caller and an observable workload. Record the baseline revision, input and data identities, work count, build flags, numerical libraries, execution layout, hardware and thread settings. Separate measurements of fixed work from time to a target accuracy. Define the scientific checks, resource budgets, repeats, warmups and minimum useful speedup before trying alternatives.

Use the project's existing reference, build, profiling and validation tools. Check which stage dominates elapsed time, including transfers and setup. If a numerical shortcut changes the algorithm, establish that it applies to the whole supported domain. Preserve operation order where required. Keep a regression case that would expose the incorrect shortcut.

## Run an experiment

1. Change one cause at a time. Reuse the implementation that owns the operation. Build a distinct candidate and preserve the baseline and input files.
2. Use the [Python API or CLI](../../README.md). For deterministic programs with complete comparable stdout, use `run` or `optimize` with `--exact-stdout`. Use a project validator for tolerances, convergence, state, stochastic uncertainty or structured output. Compare every pair including warmups. Never use the candidate as its own reference.
3. Apply the [measurement rules](../../docs/protocol.md). For MPI or GPU work, verify actual ranks, placement and active devices. Supply appropriately scoped scored arrays through `analyze` if the direct child's measurements do not cover the workload. Replaying stored observations can guide investigations. Use fresh paired runs for publication.
4. Inspect stage costs, variability, order reversals, memory and validation. Keep failures and inconclusive results visible. A cost within budget alone does not justify promotion. If the candidate passes, use the next measured bottleneck to choose the next change. Stop at the requested scope or when no justified candidate remains.

## Confirm the selected build

Compare the final selection directly with the original on independent inputs and each claimed configuration. Reuse unaffected evidence only if the relevant identities and conditions match. Report the measured scope, spread, absolute times, speedup, memory scope and unresolved cases. Keep private directories, command lines and raw logs out of published results.

When several applications need the same measurement or decision rule, improve it once in speedup-toolkit and test it against each applicable policy. Keep solver-specific validation in its project. Adopt compatible updates at normal development checkpoints without blocking independent runs.
