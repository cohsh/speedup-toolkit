# Run independent experiments

Use `batch` from Python when multiple studies can progress independently.
Assign one lane name to all tasks that compete for the same resources.
For example, two cases on the same accelerator share a lane. A case using a
separate allocation can run concurrently. Keep each timed pair in one task.

The following example takes project-provided cases, each with a unique name,
a lane, two command argument lists and an independent scientific validator.
Each command must already target the intended resources.

```python
from functools import partial
from speedup_toolkit import batch, run

def measure(cases, private_root):
    tasks = []
    for name, lane, original, proposed, check in cases:
        compare = partial(run, baseline=original, candidate=proposed,
                          output=private_root / name, validate=check,
                          repeats=6, warmups=1, first_measured="baseline",
                          policy="paired", wall_limit=1.10, rss_limit=1.05)
        tasks.append((name, lane, compare))
    return batch(tasks=tasks, workers=2)
```

Use trusted names suitable for fresh output directories in this example.
Follow the [measurement rules](protocol.md) for memory scope. A callback
can also build a program, replay evidence or call an application adapter.
Complete shared preparation before starting dependent comparisons.

## Execution contract

- The entire task list is checked before any callback runs. Names are unique
  across lanes. Callbacks must be synchronous and accept a call with zero
  arguments. Wrap functions without an inspectable signature in a Python
  function. The CLI never loads callbacks from records.
- The default `workers=1` runs tasks serially in input order. Larger values
  allow up to that many worker threads. Each lane runs in order. The next
  task from a busy lane waits outside the pool so other lanes can progress.
- Lane names coordinate one call only. The application owns resource
  placement, process isolation and distinct outputs. Keep shared state,
  working directories and the process environment stable. Wait for external
  work to finish before returning from a callback.
- `results` follows input order. Each entry holds `name`, `lane` and `status`.
  A normal return gives `completed` and the original `result`, including any
  failed scientific check. An exception gives `failed` and `error_type`.
  Later tasks continue. Interrupts such as `KeyboardInterrupt` propagate.
  The two `counts` refer to execution. Inspect each comparison's own decision
  before promoting a candidate.
