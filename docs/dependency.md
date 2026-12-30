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

1. Isolate the repeated cost or discrepancy with a distributable regression
   example. Fix the common operation on `develop`, retain numerical and work
   checks, verify affected interfaces, then commit and publish through the
   project's authorized workflow. Advance a verified milestone to `main`.
2. At this checkpoint collect the reviewed declarations into a local
   `pins` mapping keyed by consumer. Use `null` for a first adoption.
   Run `python3 -m speedup_toolkit pins consumers.json` from the verified
   release or call `check_pins(pins=declarations)`. For example,
   `{"pins":{"solver-a":null,"solver-b":null}}` checks two new consumers.
   The command reports the release and each consumer's status offline.
3. For each pending consumer, check its current declaration again for
   intervening edits. Review the adapter and proposed pin together. Switch
   the real caller, remove replaced code, replay relevant records and test
   the affected paths. Commit and publish each verified adoption through
   that project's workflow. Roll back the pin and adapter together if needed.

| Status | Action |
| --- | --- |
| `current` | Version, contract and package digest match. The revision is checked for format only. Verify publication and source provenance separately. |
| `pending` | A new dependency or a different version or digest under the same contract needs evaluation. Investigate unexpected changes at the same version. |
| `review` | Isolate a malformed declaration or contract mismatch. Continue other consumers independently. |

The checker never edits a declaration, installs software or contacts a
remote service. Never automatically replace an older pin or a different
digest at the same version. Keep the previous working version available
while a proposed update is under test.
