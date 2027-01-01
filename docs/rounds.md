# Import matched CPU, MPI, OpenMP and GPU measurements

Use [the synthetic record](../examples/rounds.json) as a schema example. A project adapter launches
the programs and reads their scientific outputs, execution counters and resource accounting.
Pass the resulting JSON object as keyword arguments to `assess_rounds(**record)`.
The same [decision rules](protocol.md) apply to direct and imported pairs.

Declare the following before measuring.

- Choose `paired` or `median`, both cost limits, repeats, warmups and the first measured side.
  Historical controls belong in `analyze` with the historical policy.
- Define `work` as a positive integer count of the same completed units for each side in each round.
  Keep a fixed workload, input, seed schedule, precision and stopping criteria. Check all other work
  counters in the adapter. For instance, a fixed number of solver steps alone cannot prove convergence.
- Set `layout` to the total MPI ranks, OpenMP threads per rank, number of distinct active GPUs across
  the run and host RSS scope. For a serial CPU executable use one rank, one thread and zero GPUs.

Supply every round in launch order. `index` and `order` must match
`schedule(repeats, warmups, first_measured)`, including negative warmup indices.
If validation fails, the adapter may stop after that complete pair. Submit
the prefix through the first failure with the original planned counts.
The result records the failed index and has no speedup. A truncated
passing or unresolved record cannot be scored.
Record the observed layout and completed work separately for each side. Read actual communicator
sizes, thread teams and device activity. Requested settings alone cannot establish these values.
Verify placement, synchronization and absence of unintended fallback in the adapter. Keep incomplete
evidence private for diagnosis. Never fill unknown fields with requested values.

Each side supplies end-to-end `wall_seconds` and positive integer `peak_rss_bytes`.
Use the same accounting method throughout.

| `rss_scope` | Meaning |
| --- | --- |
| `direct_child` | Peak of a single directly measured solver process. Exclude launcher-only readings. |
| `max_rank` | Largest individual rank peak across all ranks. |
| `job` | Peak simultaneous host RSS of the complete job, measured as a whole. |

Keep GPU memory separate from host RSS. Summing the peaks of individual ranks cannot establish a
simultaneous job peak. Include setup, transfers and completion of device work in elapsed time.

The adapter gives one `validation` per pair. A `failed` comparison stops assessment and suppresses
speedup, even during warmup. An `unresolved` comparison prevents promotion. Only return `passed`
after checking both successful executions and the required scientific agreement with the reference.
The toolkit checks the supplied fields for consistency. It cannot independently verify their source.

The example scores two pairs after one warmup. Median times are 11 and 8.5 seconds, giving about
1.294× speedup. The largest rank peak falls by 10%. These synthetic values illustrate aggregation only.
