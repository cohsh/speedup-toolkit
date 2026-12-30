# Benchmark history

Use one record per comparison. Keep the original measurements, validator output
and execution evidence in the project store. Add a record for every attempt,
including failed validation and cost regressions. Record changed workloads,
layouts or hardware under distinct identifiers.

To render the [synthetic example](../examples/history.json), set `OUTPUT` to a
fresh private directory and run

```sh
python3 -m speedup_toolkit history examples/history.json --html "$OUTPUT/index.html"
```

The command prints a JSON summary. Omit `--html` for JSON alone. Successful
report generation exits zero even if a comparison failed. Read the individual
results for decisions. In Python, call `history(records=rows)` and pass its
fresh result to `html_report(report)` for a standalone HTML string.

## Prepare the input

The top-level JSON object contains a nonempty `records` array. Each entry uses
the following fields.

| Field | Meaning |
| --- | --- |
| `date` | Measurement date in YYYY-MM-DD form. |
| `case`, `environment` | Public identifiers starting with a letter or digit, up to 64 ASCII letters, digits, hyphens or underscores. Link these to the project's published workload and execution conditions. |
| `baseline_revision`, `candidate_revision` | Public revision identifiers of 7 to 64 lowercase hexadecimal digits. Prefer full commit IDs. |
| `rss_scope` | Required with an RSS budget. Use `direct_child`, `max_rank` or `job` for host memory. |
| `observations` | One [scored comparison](protocol.md#analyze-a-record) with its validation outcome and declared budgets. For failed validation keep the planned settings and use empty objects for both sides if no scored data are available. |

The application verifies input identity, work, resource scope and numerical
agreement, including warmups. Preserve unresolved validation as `unresolved`.
Use `historical` for reused controls. Keep profiling sessions separate.

## Read and publish

The summary counts decisions and lists records newest first, preserving input
order on the same date. Each `result` comes from `analyze`. No studies are
pooled. The graph shows directly comparable ratios, including slowdowns.
An inconclusive cost decision can still have a measured ratio. Diagnostic
ratios remain in JSON only. Failed validation suppresses ratios entirely.

For GitHub Pages, review the public identifiers, revision references and
measurements before adding the generated `index.html` to the project's
configured publishing directory. Use its normal publication process. The
page requires no scripts, network requests or raw data files. Regenerate it
after appending records. Keep the input and private logs outside the site.
