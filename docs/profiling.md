# Choose the next experiment

Run `python3 -m speedup_toolkit profile examples/profile.json` or call
`profile(**record)` with the [same record](../examples/profile.json).
Collect at least two runs of the same work and configuration. Use one positive
elapsed time in seconds per run for the whole workload and each named stage,
in matching order. Exclude warmups. Use elapsed intervals on the same timeline.
Summed thread or rank times can exceed wall time and are unsuitable here.

The largest median of the per-run wall fractions identifies the measured
`bottleneck`. Inspect the range and median absolute deviation (`mad`) to see
how stable that ranking is. Timers may overlap. Each stage is assessed alone.
For example, compute occupies 60% and transfer occupies 50% of the sample run.
Use a trace to identify exposed work on the critical path before acting on
an inclusive timer.

Give each proposed change a distinct `id`, a measured `stage`, a descriptive
`method` and a hypothetical `stage_speedup` greater than one. For median
fraction `f` and stage speedup `k`, the estimated whole-run speedup is
`1 / ((1 - f) + f / k)` under Amdahl's law. This assumes the entire saving
is exposed and the remaining work is unchanged. Overlap can hide the saving.

Keep IDs of rejected and completed experiments in `attempted`. The example
skips `layout` and ranks `batch` (1.50× estimated) ahead of `blocking`
(1.43×). Ties use lexical ID order. Without untried proposals,
`next_candidate` is null. Method descriptions are inert text.

Implement one hypothesis at the operation's owner, then use the
[measurement protocol](protocol.md) to validate it independently.
Only measured results can support a promotion. Profile the selected build
again before planning the next change.

## Reuse saved profiles

Use `python3 -m speedup_toolkit rank plan.json` or `rank_profiles(**plan)`
when a new hypothesis or a completed attempt changes the plan. Supply
`cases` (a mapping from case names to saved `profile` results), `proposals`
and optional `attempted` IDs. The ranking is rebuilt from the timing
summaries and ignores old estimates. Preserve the original reports.

```python
from speedup_toolkit import profile, rank_profiles

cases = {"mesh": profile(wall_seconds=[4, 6], stages={"io": [2, 3]}),
         "other": {"reason": "unequal work"}}
plan = [dict(id="join", stage="io", method="combine writes", stage_speedup=2)]
selection = rank_profiles(cases=cases, proposals=plan)
assert selection["next_candidate"] == "join"
```

Use cases from the same validated build and environment. Each contributes
its median wall time once. Divide each time by the case estimate and sum
the projected times before forming the overall ratio. A missing timer
leaves that time unchanged. Inspect `unmeasured` in each case and across
the set. A case with just a `reason` stays visible outside both sums.
If all cases are excluded there is no next candidate. A saved profile
supports planning only. Recheck the original inputs, results and costs
before accepting a change.

## Drive an adaptive search

```python
from speedup_toolkit import explore

screen = explore(
    baseline=original_command, output=private_directory,
    inspect_stages=measure_profile, implement=build_change,
    validate=check_outputs, max_attempts=8, min_speedup=1.05,
    repeats=6, warmups=1, first_measured="baseline",
    policy="paired", wall_limit=1.10, rss_limit=1.05,
)
```

Supply two trusted Python functions. The first, `measure_profile(id, argv)`,
returns the input to `profile` for the incumbent. The second,
`build_change(id, argv, proposal)`, applies a single proposed change in
an independent source directory, builds it and returns the new argument
list. Keep the incumbent immutable. The agent or project implements these
operations with its own editing, profiling and build tools. Never interpret
method descriptions as commands.

The search tries the highest ranked remaining ID. A rejection leaves the
profile current. An acceptance triggers profiling of the new incumbent.
The loop ends when the proposal list is exhausted or the attempt count is
reached. Execution and adapter errors stop the search. Choose unique,
stable IDs across the search. Use [cached builds and checkpoints](reuse.md)
to avoid repeated preparation or measurements during recovery. Callbacks
can be invoked again on recovery and should be deterministic for a given
state. The ordered and adaptive searches use the same promotion rule.
Each attempt records the actual baseline, proposal, decision and result.
Compare the selection directly to the original before reporting it.
