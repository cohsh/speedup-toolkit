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

## Save completed tasks as they finish

A long task can outlive an allocation. Give `batch` a private
`checkpoint` directory and a [study context](reuse.md#resume-a-matched-study)
to retain a separate receipt as each callback finishes. Use a separate
directory for task outputs. Keep one matched comparison in each task.
Individual runs in a pair already have their own [recovery rules](reuse.md).

```python
options = dict(tasks=tasks, workers=2, checkpoint=private_root / "receipts",
               context=context)
report = batch(**options)
```

Use a concrete list for `tasks` if the caller will use it more than once.
The context must identify the entire experiment, including the actual
inputs, builds, callback code, numerical limits, required work, placement
and validation protocol. The toolkit also binds its release, the worker
count and the ordered list of names and lanes. It cannot inspect the
meaning of a callback. Return small JSON objects with string keys and
finite values. Store the output digests needed to repeat validation.

After interruption, reconcile outstanding work with the execution system.
A missing receipt does not prove a job stopped. Once every unrecorded task
is safe to start again, supply the same plan and a trusted verifier.

```python
def verify(name, result):
    return replay_and_validate(name) == result

report = batch(**options, resume=True, verify=verify)
print(report["reused"])
```

Here `replay_and_validate` is application code that reads the original
evidence, checks its identity and reproduces the scientific decision.
The verifier must return the boolean `True` for each normal return,
including a reproduced negative decision. A changed plan, unreadable
receipt or failed verification stops recovery before any pending task
starts. A recorded callback exception stays failed without calling the
verifier. Investigate it separately. Missing tasks alone are launched.
A new run of an interrupted task should use a fresh output directory or
its own validated checkpoint. The summary stays in input order, even if
a later slot finished first. A receipt is a private execution record and
cannot authorize publication or promotion.
