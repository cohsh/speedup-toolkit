# Keep benchmarking tools reproducible

Pin the toolkit in a consumer's development tools. Keep the solver build
independent. Use one trusted, immutable installation per release and leave
active studies on the version they started with.

## Prepare a declaration

Verify the published stable revision and review its changes, contract and
MIT license. From that clean source tree set `REVISION` to the verified
40-character commit ID. Generate a proposed JSON declaration with

```sh
python3 -B - "$REVISION" <<'PY'
import json
import sys
from speedup_toolkit import release

print(json.dumps(dict(release(), revision=sys.argv[1]), sort_keys=True))
PY
```

The consumer keeps this reviewed object with its adapter. It contains
`version`, `contract`, `digest` and `revision`. The digest covers every
Python source under `speedup_toolkit`. The toolkit maps package-relative
names with forward slashes to the SHA-256 hex digests of their contents.
It hashes the sorted, compact JSON mapping with SHA-256. Changes to
documentation outside the package leave the digest unchanged.

## Check at startup

Use a fresh process with a trusted, unpacked installation of the pinned
revision. In the consumer's benchmark entry point, before building or
running any case, check the stored declaration once.

```python
from speedup_toolkit import load_json, require_pin

require_pin(load_json(pin_path.read_text(encoding="utf-8")))
```

A mismatch raises `ImportError`. Keep the installation unchanged throughout
the run. This check reads source files after import. Verify installation
provenance separately. Never derive the expected digest from the installation
being checked.

## Return a shared improvement

Use a private channel for projects maintained on one machine. Keep it outside
the repositories and sites. The commands below use a fresh directory named
by `STORE` under an existing owner-only parent, and `PIN` names the consumer's
`speedup-toolkit.json` in an idle development checkout. Register each project
once, even before first adoption. Share each immutable installation across compatible
studies and keep the harness fixed for each active study.

```sh
python3 -m speedup_toolkit channel "$STORE" register solver-a "$PIN"
python3 -m speedup_toolkit channel "$STORE" updates
python3 -m speedup_toolkit channel "$STORE" feedback solver-a warmup-order
```

1. **At startup and between studies**, read `updates` and inspect unresolved
   cases. A project finding a common problem supplies a small, distributable
   synthetic reproduction. Use its short identifier for `feedback`. Store the
   example in the approved test workspace under that ID. The channel keeps
   the ID and reporting projects. Use only approved public case names.
   Keep paths, logs and accounts out of identifiers. Repeat reports merge. Give a new
   regression after a fix its own ID.
2. **In the toolkit**, reproduce the case, find the common owner, change it
   once on `develop`, and check the API, CLI and affected consumers. Increase
   the version when package contents change. Commit and publish through the
   authorized workflow. Keep the previous stable release available during
   development. Continue independent optimization work while checks run.
3. **After verifying publication on main**, run the following from its
   verified, unpacked source. Supply the full published revision. Repeat
   `--resolves` for each demonstrated fix or omit it for an ordinary release.
   The announcement records the package loaded by this process. The channel
   cannot verify publication, ancestry or the origin of a local tree.

```sh
python3 -m speedup_toolkit channel "$STORE" stable "$REVISION" --resolves warmup-order
python3 -m speedup_toolkit channel "$STORE" updates
```

Each case keeps the first release that resolved it. Each project reports its
own observed declaration. The report reads the actual files again on every
call. It distinguishes a published fix from a consumer adopting it. A local
pin alone provides no proof that the consumer has been deployed.

| Project status | Action |
| --- | --- |
| `current` | Same version, contract and package digest. Keep the pin and skip compatibility work for documentation-only revisions. |
| `update` | Test the newer compatible release in isolation. |
| `missing` | Prepare the first adapter, validator and installation before testing. |
| `waiting` | No verified stable version has been announced. |
| `review` | Isolate an unreadable or invalid declaration, contract change, downgrade or conflicting package identity. Continue other projects independently. |

## Adopt independently

Use the announced package in a fresh process. In an idle development
checkout, run one trusted compatibility checker per pending consumer.

```sh
python3 -m speedup_toolkit channel "$STORE" adopt solver-a --check "$CHECKER"
```

`CHECKER` must be an absolute executable path supplied directly on the command
line. Arguments may follow it. The checker receives the proposed JSON pin on
standard input. It must test a separate candidate with that pin and the
corresponding toolkit installation, verify the adapter, numerical checks,
restart and archived results, and exit zero only on success. Keep its output
private. The command redirects checker output to standard error. Never run
a checker chosen by a data file. The equivalent Python call is
`Channel(store).adopt("solver-a", validate)`. The callback receives a copy of
the proposed declaration and must return the boolean `True` to accept it.

The command locks one consumer during its check. Other projects can proceed.
Use [batch](batch.md) for independent tests on disjoint resources. A successful
check replaces only the registered development declaration, atomically.
A failed check leaves the old file intact. A changed announcement or pin
returns `stale` and requires a new check. Keep one writer for each checkout.
If interrupted, read `updates` and retry pending work. Repeating a completed
update skips the checker. The CLI exits 1 for review, failed or stale outcomes,
and 2 for command or execution errors.

Switch real callers and remove replaced code in the same consumer change.
Review and publish the adapter, tests and declaration together. Provision
the exact new installation before starting new studies. Resume existing work
on its original environment. Roll back the entire consumer change together
if needed. The channel never installs software, changes an active process,
contacts a service or publishes a repository.

## Inspect a one-time snapshot

Use `python3 -m speedup_toolkit pins consumers.json` or
`check_pins(pins=declarations)` for an offline comparison against the local
package without a channel. For example, `{"pins":{"solver-a":null}}` checks
a first adoption. The snapshot reports `current`, `pending` or `review`.
Pending includes all package differences under the same contract. Inspect
direction and provenance before any change. The revision is checked for
format only.
