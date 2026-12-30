# Measurement rules

## Decide what stays fixed

Define the input, work count, result fields and units, validation policy, stopping rules, software versions and execution layout before comparing. Use a quiet allocation. Hold compiler options, library threading and placement fixed except for the specific variable under study. Separate profiling from final timing. Store raw evidence outside distributed files.

The runner hashes each executable before and after the comparison. An interpreter digest alone cannot identify the script, imported libraries or data. The caller must pin those inputs and prevent changes during execution. Use isolated, trusted wrappers or the Python API. The working directories isolate files by convention and provide no security sandbox.

## Execute and validate

`schedule(repeats, warmups, first_measured)` yields an index and a pair of side names. The first scored pair is index zero. Earlier negative indices are warmups. With one warmup and `first_measured="candidate"`, the warmup starts with the baseline. The next pair starts with the candidate. The following pair reverses the order again.

The runner times complete child launches with a monotonic clock. Peak resident memory comes from the operating system's per-child wait record. Linux KiB are converted to bytes. macOS reports bytes directly. This measure does not represent aggregate node memory, remote MPI ranks or accelerator memory. Do not use launcher RSS to assess distributed memory. A distributed adapter must establish the same scope on both sides before passing observations to `analyze`.

An execution error stops the study. The validator runs after every complete pair. It receives the baseline first even if the candidate ran first. A failed check in any round, including a warmup, invalidates the comparison. An unresolved check remains unresolved. Only scored costs enter statistics. The runner retains private files for investigation.

## Analyze a record

`analyze(**record)` and the CLI accept the fields in [the example](../examples/paired.json). The CLI reads one JSON object from a path or standard input. It never executes commands found in a JSON record.

- Each side supplies exactly `repeats` positive finite wall times in seconds. For a memory check add `rss_limit` and an equally long array of positive integer `peak_rss_bytes` on both sides. Exclude warmups exactly once. Confirm identity, order and completeness before exporting arrays.
- Supply independent validation status and predeclared limits. A limit of 1.10 permits a candidate cost up to 110% of the baseline. Equality is within budget.
- Speedup is the baseline median divided by the candidate median. Budget checks use the opposite direction. The relative RSS change is the candidate median divided by the baseline median, minus one. Negative values indicate savings.
- MAD is the median of the absolute deviations from the sample median. Paired cost ratios crossing one indicate a reversal. Neither statistic establishes significance. A single pair cannot show repeatability.

| Policy | Cost ratio used for the decision |
| --- | --- |
| `paired` | Candidate divided by baseline for each contemporaneous round. Keep the order of the two series aligned. |
| `median` | Candidate median divided by baseline median. Pairwise costs remain available for diagnosis. |
| `historical` | Bound all cross-session combinations using the extrema of the two positive series. Results are diagnostic only. |

For a range of ratios, all above the limit means regression, all within means within budget, and a mixture is inconclusive. Any metric regression remains visible even if another decision is inconclusive. Historical or unresolved results never authorize promotion. Do not claim a speedup from an invalid comparison.

For `run` and `analyze`, the exit codes are 0 for within budget, 1 for regression, 2 for invalid comparison or command error and 3 for inconclusive. For `optimize`, exit 0 indicates a selected candidate, 3 indicates that the baseline was retained, and 2 indicates a command or execution error. A rejected proposal remains in the attempt list. The `observations` object from a completed direct run can be passed back to `analyze`. Reanalysis of costs alone does not repeat validation.

## Describe paired measurements

Use `describe_pairs(baseline, candidate)` or the `describe` command for
descriptive statistics without a performance budget. Supply two nonempty
arrays of the same length in matched order. Exclude warmups and use the
same units on both sides.

```sh
echo '{"baseline":[6,2,10,4],"candidate":[2,4,5,4]}' | speedup-toolkit describe
```

Each side has a minimum, median, maximum and MAD. In this example the
medians are 5 and 4, so `baseline_over_candidate` is 1.25 and
`candidate_over_baseline` is 0.8. The `paired_baseline_over_candidate`
distribution summarizes the four ratios 3, 0.5, 2 and 1. Its median is
1.5. The ratios span both sides of 1, so `order_reversal` is true.

A zero stage time contributes to the distribution. A missing observation
(`None` in Python or `null` in JSON) makes its side's summary unavailable.
If either side contains a zero or missing value, both ratios, the paired
distribution and the reversal flag are unavailable. The CLI reports
unavailable fields as `null`. Negative, nonfinite and nonnumeric values
are errors. Use `summarize(values, allow_missing=True)` for an individual
series with these rules.

Exit code 0 from `describe` means the description succeeded. It supplies
no verdict on numerical validity or budgets. Budget checks still require
complete, positive costs.

## Integrate a benchmark driver

Use `schedule(repeats, warmups, first_measured)` for the entire run. To start the
first warmup with the baseline, choose `candidate` for an odd warmup count and
`baseline` otherwise. To always start scoring with the baseline, choose
`baseline` regardless of warmup count. Convert the signed index to a one-based
launch round with `index + warmups + 1`.

Use `summarize(samples)` for a complete series of positive costs.
`compare_metric(baseline, candidate, policy=..., limit=...)` returns the metric
dictionary used by `analyze`. When an archive requires explicit ratios across
sessions, request `policy="historical", all_pairs=True`. The additional
`historical_candidate_over_baseline` list iterates over baseline values first,
then candidates. It costs quadratic space. Leave it off for linear-space
bounds. `combine(statuses)` merges nonempty groups in descending priority of
invalid, regression, inconclusive and within budget. Metric results alone
cannot authorize promotion. Pass scientific checks through `analyze` or
[assess_rounds](rounds.md) before interpreting them.
