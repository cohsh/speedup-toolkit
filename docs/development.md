# Optimization workflow and implementation priorities

## Public contracts reviewed

The starting point is the direct runner and the [archive comparison](validation.md) in 0.1. The latter checks aggregated costs. It cannot certify a solver run.

| Public specification | Reusable work | Application responsibilities |
| --- | --- | --- |
| [mVMC](https://github.com/cohsh/mVMC/blob/5e6516e5c3eba22e01923beede6c8ba868a09f43/benchmarks/README.md) | Alternating rounds with baseline first in the scored sequence, paired costs for six repeats, all-pairs bounds for a stored control, immutable evidence and coverage of failed cases | Proposal counts, seed and trajectory alignment, uncertainty from independent samples, convergence, actual placement and device execution. Aggregate the intended seed ensemble before scoring a round. Keep mixing and time to precision separate. |
| [OpenMX](https://github.com/cohsh/OpenMX-GitHub/blob/238b3b30f74e21886d924224e5d81bc3beb95c11/docs/benchmarks.md) | Baseline first in the complete sequence, three scored pairs for standard, ratio of medians, per-stage distributions, exact build identity, focused work and restart | Inputs and data, SCF history, energies, forces, stress, structure, spin state, actual ranks and accelerator activity. Convert maximum process RSS from KiB to bytes once. Preserve absent timers and distinguish overlapping regions. |
| [Port2Rust](https://github.com/cohsh/port2rust/blob/34b3e3bb0a07be10b4d8e8cbd72469d2fadf1df7/docs/planning.md) and its [release workflow](https://github.com/cohsh/port2rust/blob/34b3e3bb0a07be10b4d8e8cbd72469d2fadf1df7/docs/feedback.md) | Separate artifact, observation and decision lifetimes. Share preparation across independent cases. Keep a fixed dependency during work. Advance consumers independently after release. | Each consumer owns its dependency declaration, numerical contract, build recipe and acceptance tests. |

These are design constraints from public documentation. The toolkit distribution uses original Python code and synthetic examples. It includes no solver sources, scripts, datasets or benchmark archives.

## Order of work and acceptance criteria

1. **Unify scoring and execution order.** Expose the same primitives to adapters, the direct runner and the CLI. Test both first-side conventions, strict counts, failed warmups, paired versus median decisions and memory scope. Require independent checks on both arms.
2. **Reduce repeated development work.** Keep a private record per complete unit, including failures. Reuse verified artifacts and matching observations, recheck decisions separately, and avoid launching duplicate work. Measure calls avoided on a second pass. Keep each timed pair serial. Only independent allocations can overlap.
3. **Close the agent loop.** Rank measured stages without summing overlapping timers. Try one change at a time. Confirm against the original on independent data. Keep an auditable history including regressions. Derive tables and plots from the same scored data.
4. **Migrate consumers incrementally.** Start with scheduling and metric summaries. Replay existing archives and run the consumer's protocol, restart and reporting tests. Retire the old implementation in the change that switches the real caller. Move build and reuse logic only after the identity fields, failure records and invalidation rules have parity. Preserve each project's publication policy.
5. **Extend coverage.** Add adapters for further measurement scopes as evidence becomes available. Verify each new hardware path against real placement and resource telemetry before making performance claims. Track preparation time, cache hits, executed pairs and confirmed improvements per unit of development time separately from solver speedup.
