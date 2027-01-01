# speedup-toolkit

Automated performance optimization and numerical validation for scientific software.

Profile a workload, rank hypotheses, test focused changes and report what happened. A project or coding agent supplies build and editing callbacks, workload identities and scientific checks. The toolkit coordinates the search and returns decisions. It never installs a winner.

## Try it

Use Python 3.9 or later. The library uses only the standard library. Run from this directory or install the `speedup-toolkit` command with `python3 -m pip install .` in a development environment.

```sh
python3 -m speedup_toolkit analyze examples/paired.json
```

The [example](examples/paired.json) compares a baseline of 10 seconds with measurements of 8, 9 and 12 seconds. The median speedup is 1.111×. One pair exceeds the 10% time budget, so the paired verdict is `inconclusive` and the command exits 3. A median-only policy on these same observations would pass. Specify the policy and limits before measuring.

## Plan, validate and report

```sh
python3 -m speedup_toolkit profile examples/profile.json
python3 -m speedup_toolkit rounds examples/rounds.json
python3 -m speedup_toolkit history examples/history.json --html index.html
```

- [Rank bottlenecks and proposals](docs/profiling.md) using measured stage fractions and explicit hypotheses. [Replan from saved profiles](docs/profiling.md#reuse-saved-profiles) without repeating the measurements.
- [Describe paired measurements](docs/protocol.md#describe-paired-measurements) with optional stage timings and no budget decision.
- [Import matched rounds](docs/rounds.md) from CPU, MPI, OpenMP and GPU adapters. Verify actual work, layout and host memory scope for every trial.
- [Generate a static history](docs/history.md) from approved observations, including failures and inconclusive comparisons. The example writes a new file.
- See the [design and priorities](docs/development.md) for project boundaries and the integration sequence.

## Keep projects on a tested release

Use a [private update channel](docs/dependency.md#return-a-shared-improvement)
to report shared regression cases, announce verified stable releases and
check each project's actual declaration. Test and update consumers independently.
Keep running studies on their original installation.

## Automate the development loop

1. Connect the real profiler and the project's source editing and build tools to [`explore`](docs/profiling.md#drive-an-adaptive-search). Reprofile after an accepted change. Use `optimize` for a predetermined sequence.
2. [Cache immutable builds and resume complete pairs](docs/reuse.md). Add `--context study-context.json` when first measuring to enable restart with the same arguments. Check the number of new and reused pairs.
3. [Run independent experiments](docs/batch.md) on disjoint resources. Keep competing measurements in a single lane. [Checkpoint each completed task](docs/batch.md#save-completed-tasks-as-they-finish) before a longer case can interrupt the batch.
4. Confirm against the original, preserve failures and generate a static report. See [project integration](docs/dependency.md) for fixed versions, independent updates and returning shared fixes.

## Measure two programs

On Linux or macOS, use trusted executables that run without arguments and produce deterministic, nonempty standard output. Choose a fresh directory under a private parent. For example, run

```sh
speedup-toolkit run --baseline ./original --candidate ./proposed \
  --output study --exact-stdout --warmups 1 --repeats 6 \
  --first-measured baseline --policy paired --wall-limit 1.10 --rss-limit 1.05
```

Each pair runs sequentially, alternating the starting side. Both programs run in fresh directories with standard input closed. All output files, including those from warmups, remain in the study directory. Keep them private. The CLI checks that the same output bytes appear throughout the study. Use a project validator for floating-point tolerances, stochastic output, convergence or variable diagnostics.

## Screen several changes

```sh
speedup-toolkit optimize --baseline ./original \
  --candidate layout ./layout-build --candidate blocked ./blocked-build \
  --output search --exact-stdout --warmups 1 --repeats 6 \
  --first-measured baseline --policy paired --wall-limit 1.10 --rss-limit 1.05 \
  --min-speedup 1.05
```

The first comparison uses the original. A candidate becomes the next baseline only when validation passes, its costs are within the chosen budgets and its median speedup reaches the explicit minimum. Inspect `attempts` for rejected changes. This ordered search depends on proposal order. Confirm the final selection against the original on independent inputs. Do not multiply intermediate ratios.

## Use a project validator

```python
from speedup_toolkit import run

result = run(
    baseline=["/path/to/original", input_path],
    candidate=["/path/to/candidate", input_path],
    output=study_path, validate=check_results,
    repeats=6, warmups=1, first_measured="baseline",
    policy="paired", wall_limit=1.10, rss_limit=1.05,
)
```

Supply absolute input paths. The callback `check_results(baseline, candidate)` receives two `Trial` objects in that order, with `directory`, `stdout`, `wall_seconds`, `peak_rss_bytes` and `exit_code`. Check the actual workload and scientific outputs and return `passed`, `failed` or `unresolved`. A failure suppresses the speedup. Unresolved science prevents promotion. The same options apply to `optimize`, replacing `candidate` with an iterable of `(name, argv)` entries and adding `min_speedup`.

See [measurement rules](docs/protocol.md), [validation against published records](docs/validation.md) and the optional [agent skill](skills/speedup-toolkit/SKILL.md). The direct runner measures single-host child processes. Project adapters can supply matched rounds or scored arrays from other environments. It does not schedule cluster jobs, verify machine placement or generate source changes.

## Tests

```sh
python3 -m unittest discover -s tests
```

Tests use synthetic measurements, temporary files, worker threads and short-lived child processes. They need no solver, network access or credentials.

## License

[MIT](LICENSE)
