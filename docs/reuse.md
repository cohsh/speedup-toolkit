# Reuse work within an experiment

Use trusted executables and a private parent directory on a local filesystem
with working advisory locks and atomic file replacement. Keep the source,
dependencies and environment immutable for the duration of each operation.
These caches detect accidental changes. They do not authenticate their writers.

## Share a build

```python
from speedup_toolkit import cached_build

artifact = cached_build(
    cache=private_cache, source=source_digest, recipe=recipe_digest,
    toolchain=compiler_identity, dependencies=dependency_digest,
    build=compile_program,
)
command = [artifact["executable"]]
```

Derive each identity from actual contents and settings, including uncommitted
changes, build scripts, target architecture, flags, numerical libraries and
their versions. The four nonempty strings form one cache key. A callback
receives a fresh directory and must produce a self-contained executable
called `program`. Raise on failure. A failed attempt never becomes a hit.
Simultaneous callers for the same key wait for the first builder and verify
the executable digest. Different keys can run independently. Inspect
`reused`, `key` and `sha256`. Keep an altered or missing artifact for
diagnosis and use a clean cache after investigating.

## Resume a matched study

Pass a JSON object as `context` to `run`, `optimize` or `explore`.
The CLI accepts the same object in a file via `--context` on `run` and
`optimize`. Supply exactly these five fields with identities from the
project. The following example shows the shape only.

```json
{
  "input": "fixed-grid-v2",
  "environment": "cpu-1x4-v3",
  "work": 256,
  "validator": "residual-check-v1",
  "session": "screen-01"
}
```

- Bind `input` to the actual input, datasets, seeds and stopping rules.
  Bind `environment` to the hardware, immutable build dependencies, scripts,
  runtime, placement, thread settings and any other influences on the result.
  The caller is responsible for refreshing these identifiers.
- Set `work` to a positive integer. Verify actual work and numerical agreement
  in a read-only validator, identified by `validator`. The declared count
  alone proves nothing about execution. Use a fresh validator instance on
  each invocation. It sees every complete pair again, including warmups.
- Keep `session` fixed only within one comparable experiment. The runner
  also binds the toolkit release, commands, executable digests, schedule,
  policy and budgets. The search binds the candidate and incumbent IDs
  and minimum improvement. Keep proposal order stable when resuming.

Repeat the call with the same output directory. The writer holds an exclusive
lock for each comparison. Only complete pairs enter the checkpoint.
Each completed attempt records the costs, validation result and digest of
all regular output files. Do not create links or special files. A changed
record, output, validation outcome or identity stops the run. An invalid
pair stays invalid. A process error stops execution. Resolve the cause and
check for outstanding work before resuming. After interruption the incomplete
pair runs again in a new directory, preserving the earlier files. Inspect
`measured_pairs` and `reused_pairs`, both of which include warmups.

Without a context the output directory must be new. For a changed decision
rule, reanalyze the existing `observations` for diagnosis. Do not change a
threshold to promote a measured candidate. Use a fresh output directory
and an independent input for final confirmation. Never splice an old single
arm into a new pair. Keep all checkpoints and raw logs outside public files.
