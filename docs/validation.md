# Validation against public performance records

This release uses a common comparison of scored observations, with a choice of decision rules. Its design references the published [mVMC measurement specification](https://github.com/cohsh/mVMC/blob/0bb1bd94f6229e3986fc4ae2f11bfc77656bf6a7/benchmarks/README.md#interpret-the-report) and [OpenMX measurement specification](https://github.com/cohsh/OpenMX-GitHub/blob/d84c102bba4373dd76ed7c839587b372ec43a1e5/docs/benchmarks.md#interpret-the-checks). No solver code, native measurement scripts, data files or reference archives are included. The test suite uses independent synthetic examples.

## Scored observations

Four public standard archives provided 20 rows. The comparison covered the 40 wall-time and memory budget decisions in these records. The archive arrays already exclude warmups.

| Archive | Normalization and checks |
| --- | --- |
| mVMC [first](https://github.com/cohsh/mVMC/blob/0bb1bd94f6229e3986fc4ae2f11bfc77656bf6a7/docs/data/2026-12-29-standard-a189ee6e509d6209.json) and [second](https://github.com/cohsh/mVMC/blob/0bb1bd94f6229e3986fc4ae2f11bfc77656bf6a7/docs/data/2026-12-29-standard-e8364b54261ef5d8.json) | For each of 12 rows, use six aligned trials and the stored limits. Compare both cost verdicts with the saved decisions. Preserve convergence and precision holds separately. |
| OpenMX [first](https://github.com/cohsh/OpenMX-GitHub/blob/d84c102bba4373dd76ed7c839587b372ec43a1e5/benchmarks/history/2026-12-29-standard-5c7d02342e45.json) and [second](https://github.com/cohsh/OpenMX-GitHub/blob/d84c102bba4373dd76ed7c839587b372ec43a1e5/benchmarks/history/2026-12-29-standard-e4064c1af556.json) | For each of eight cases, use three scored pairs, convert process RSS from KiB to bytes and apply the [v1 limits](https://github.com/cohsh/OpenMX-GitHub/blob/d84c102bba4373dd76ed7c839587b372ec43a1e5/benchmarks/v1.json) to the ratios of medians. Compare against each case's recorded regression flags. |

The cost decisions agreed for all 20 rows. Two mVMC timing series gave mixed paired results. The [published mVMC table](https://github.com/cohsh/mVMC/blob/0bb1bd94f6229e3986fc4ae2f11bfc77656bf6a7/BENCHMARKS.md) also provided a rounded speedup check for one optimization case. The four speedups and relative memory changes in the first OpenMX record matched the [published table](https://github.com/cohsh/OpenMX-GitHub/blob/d84c102bba4373dd76ed7c839587b372ec43a1e5/BENCHMARKS.md) at display precision.

These checks concern aggregation only. They do not establish convergence, statistical precision, warmup validity or physical equivalence. Neither solver was executed for this comparison.

## Replay after adding project adapters

The 0.2 comparison covers the four archives above and a [fifth OpenMX record](https://github.com/cohsh/OpenMX-GitHub/blob/238b3b30f74e21886d924224e5d81bc3beb95c11/benchmarks/history/2026-12-30-standard-cd63b6269fc7.json).
All 48 individual cost decisions agreed across 24 rows. For this replay
validation was explicitly unresolved. Only the time and memory decisions
were compared. No solver was run and no change was promoted.

Synthetic tests exercise restart after a partial pair, rejection of altered
evidence and changed conditions, replay with zero new launches, one build
for two competing requests and independent worker lanes. These are checks
on execution counts and correctness. They establish no solver speedup.

## Check repeatability before promotion

A successful exit and a converged run can still give different values
of a sensitive observable. Fix the input, layout, software, measured work
and limits before inspection. Repeat both builds from independent fresh
starts. Retain the trajectory of the residual and the stopping reason,
as well as the final observables.

For each layout, compare repeats within the original, repeats within the
candidate and the original against the candidate. With three starts per
build there are three comparisons within each build and nine cross-build
comparisons. These comparisons share observations. They are diagnostic
checks, not nine independent timing pairs. A fixed-operator check isolates
one numerical stage. It cannot establish agreement of independent iterative
solutions. Keep a failed comparison visible even when another layout or a
different solver passes.

When an allocation stops partway through, retain completed task receipts,
record missing comparisons and check the actual work before retrying.
Keep runs at a new process or thread count separate. Never substitute a
different layout for a missing side or use concurrent diagnostic runs for
an end-to-end timing claim.
