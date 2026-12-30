"""Measure two programs or assess a saved comparison."""

import argparse
import json
from pathlib import Path
import sys

from . import analyze, exact_stdout, optimize, run
from .analysis import POLICIES, SIDES


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(prog="speedup-toolkit", description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    analyze_parser = modes.add_parser("analyze", help="read scored observations from a JSON file or stdin")
    analyze_parser.add_argument("file", nargs="?", default="-")
    direct = argparse.ArgumentParser(add_help=False)
    direct.add_argument("--baseline", type=Path, required=True, nargs=1)
    direct.add_argument("--output", type=Path, required=True)
    direct.add_argument("--exact-stdout", action="store_true", required=True)
    direct.add_argument("--repeats", type=int, required=True)
    direct.add_argument("--warmups", type=int, required=True)
    direct.add_argument("--first-measured", choices=SIDES, required=True)
    direct.add_argument("--policy", choices=POLICIES[:2], required=True)
    direct.add_argument("--wall-limit", type=float, required=True)
    direct.add_argument("--rss-limit", type=float)
    measure = modes.add_parser("run", parents=[direct], help="measure two deterministic executables")
    measure.add_argument("--candidate", type=Path, required=True, nargs=1)
    search = modes.add_parser("optimize", parents=[direct], help="screen a series of trusted builds")
    search.add_argument("--candidate", action="append", nargs=2, metavar=("ID", "PATH"), required=True)
    search.add_argument("--min-speedup", type=float, required=True)
    args = vars(parser.parse_args(argv))
    try:
        mode = args.pop("mode")
        if mode == "analyze":
            path = args["file"]
            raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
            request = json.loads(raw, object_pairs_hook=_unique)
            result = analyze(**request)
        else:
            args.pop("exact_stdout")
            if mode == "optimize":
                candidates = [(name, [path]) for name, path in args.pop("candidate")]
                result = optimize(validate=exact_stdout(), candidates=candidates, **args)
            else:
                result = run(validate=exact_stdout(), **args)
        print(json.dumps(result, allow_nan=False, sort_keys=True))
        if mode == "optimize":
            return 0 if result["selected"] != "baseline" else 3
        return {"within_budget": 0, "regression": 1, "invalid": 2, "inconclusive": 3}[result["status"]]
    except (TypeError, ValueError, OSError, OverflowError, RuntimeError) as exc:
        parser.error(str(exc))
