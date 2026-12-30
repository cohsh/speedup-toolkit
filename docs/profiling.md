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
