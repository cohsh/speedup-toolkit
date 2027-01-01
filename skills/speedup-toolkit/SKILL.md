---
name: speedup-toolkit
description: Automate scientific software optimization. Profile bottlenecks, select and implement changes, reuse verified builds and observations, check numerical agreement, measure CPU, GPU, MPI or OpenMP costs and prepare a performance history. Return fixes to the toolkit and update consumers to tested stable releases.
---

# Optimize scientific software

## Start or resume

Read the project's benchmark specification and [toolkit contract](../../README.md). Find the real implementation, caller, validator, baseline build and pending jobs. Use the consumer's pinned toolkit. At startup, after a stable release and between studies, follow [the update procedure](../../docs/dependency.md#return-a-shared-improvement). Read the private channel's `updates` report and register missing consumers. Never change an active installation. Do independent work while an update or another case is under review.

Define input and data identities, units, seeds, exact work, convergence, precision, physical state, uncertainty requirements and stopping rules. Separate fixed work from time to accuracy. Pin the original revision, toolchain, flags, libraries, hardware, placement, threads, accelerator settings, warmups and repeats. Declare budgets and the minimum useful improvement before inspecting results.

## Run the loop

1. **Measure.** Profile the real path separately from final timing. Include setup, transfers, synchronization, communication and I/O. Capture aligned elapsed samples. Use [profile](../../docs/profiling.md) to rank individual stages. Use [describe_pairs](../../docs/protocol.md#describe-paired-measurements) for stage timings, including zeros or missing observations. Avoid summing overlapping timers. Check whether the leading stage lies on the critical path.
2. **Choose.** For each change record a unique ID, affected stage, mechanism, expected stage speedup, cost and numerical risk. Use [rank_profiles](../../docs/profiling.md#reuse-saved-profiles) to update a plan from the same verified case profiles. Keep missing stages and excluded cases visible. Inspect the top untried hypothesis. Treat its estimated whole-program effect as a planning aid. Rule out unsupported approximations and changes that reduce the required work.
3. **Implement.** Locate the owner of the operation and all callers. Make one focused change in an isolated candidate. Replace redundant paths. Keep the original build and reference data immutable. Add a regression case that would detect an incorrect shortcut. Use [cached_build](../../docs/reuse.md) with content-derived identities when the executable is self-contained.
4. **Validate.** Start with a discriminating input. For sensitive observables [compare independent repeats](../../docs/validation.md#check-repeatability-before-promotion) within each build and across builds. Compare both successful executions, including every warmup. Check actual work, scientific observables, trajectories or uncertainty, stopping conditions and state. Retain failed evidence. Use exact stdout only for complete, deterministic, nonempty results. Never use a candidate as its own reference.
5. **Time.** Use [run](../../docs/protocol.md) for direct processes. Pass measured work and layout to [assess_rounds](../../docs/rounds.md) for distributed or accelerated runs. Check active devices, ranks, placement, transfers and fallback separately. Keep host and device memory separate. Do not report launcher RSS as a distributed peak.
6. **Decide.** Inspect per-metric status, absolute medians, MAD, reversals, speedup, memory and validation. Only promote a validated improvement within every declared limit and above the agreed minimum or equal to it. Investigate uncertainty and noisy single pairs. Reuse the complete matched evidence only within the same study. A stored single-arm control is diagnostic.
7. **Record.** Keep proposals, artifact identities, observed conditions, elapsed preparation time, new and reused pairs, decisions and failures in the private experiment record. Prepare a [history](../../docs/history.md) from approved fields. Use the project's reporting and publication checks, inspect generated pages and verify the published result. Keep raw logs, command lines, private locations and machine identifiers out of distribution.
8. **Continue.** Reprofile each accepted build. After a rejection try the next justified proposal for the same incumbent. Stop at the agreed scope or when no justified proposal remains. Use [explore](../../docs/profiling.md#drive-an-adaptive-search) with trusted callbacks, or optimize for an ordered list. Run [independent cases](../../docs/batch.md) concurrently only on disjoint resources. Keep timed pairs serial. [Save each complete task](../../docs/batch.md#save-completed-tasks-as-they-finish) for long batches. Reconcile outstanding jobs and verify saved evidence before resuming.

## Confirm and return improvements

Compare the final selection directly with the original on independent inputs and every claimed configuration. Use fresh pairs for publication. Never multiply intermediate ratios. Preserve slowdowns, failures and unmeasured conditions. Distinguish a screening decision from confirmation. Report measured scope and remaining gaps.

For a defect or repeated cost shared across projects, report the approved synthetic case ID through `feedback`. Check existing reports and fix the common implementation once on develop. Verify the regression and consumer contracts, commit and publish through the authorized workflow. After verifying main, record `stable` with the full revision and resolved case IDs. Run `updates` for every registered consumer. Keep the shared channel outside the distribution.

For each missing or outdated pin, prepare an isolated candidate and use `adopt` with the project's trusted compatibility check. Check the result again. Publish each verified adapter and pin change together with removal of the replaced implementation. Continue other projects if one check fails. Keep solver-specific science and publication rules in the consumer. Use the new release for new work and the original release for a resumed study.
