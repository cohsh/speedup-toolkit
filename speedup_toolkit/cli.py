"""Measure two programs or assess a saved comparison."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from . import (Channel, analyze, assess_rounds, check_pins, describe_pairs, exact_stdout, history, html_report,
               load_json, optimize, profile, rank_profiles, run)
from .analysis import POLICIES, SIDES


def _channel(args):
    channel = Channel(args.pop("store"))
    action = args.pop("action")
    if action == "adopt":
        command = args.pop("check")
        if not command or not Path(command[0]).is_absolute():
            raise ValueError("Specify an absolute compatibility checker path")

        def validate(pin):
            result = subprocess.run(command, input=json.dumps(pin).encode(), stdout=sys.stderr)
            return result.returncode == 0

        args["validate"] = validate
    return getattr(channel, action)(**args)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="speedup-toolkit", description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    readers = {"analyze": analyze, "rounds": assess_rounds, "profile": profile, "history": history,
               "rank": rank_profiles, "pins": check_pins, "describe": describe_pairs}
    for name, reader in readers.items():
        command = modes.add_parser(name, help=reader.__doc__)
        command.add_argument("file", nargs="?", default="-", help="JSON file or - for stdin")
        if name == "history":
            command.add_argument("--html", type=Path, help="create a new static report")
    shared = modes.add_parser("channel", help=Channel.__doc__)
    shared.add_argument("store", type=Path, help="private coordination directory")
    actions = shared.add_subparsers(dest="action", required=True)
    for name in ("register", "feedback", "stable", "updates", "adopt"):
        action = actions.add_parser(name, help=getattr(Channel, name).__doc__)
        if name in ("register", "feedback", "adopt"):
            action.add_argument("project")
        if name == "register":
            action.add_argument("pin", type=Path)
        elif name == "feedback":
            action.add_argument("case")
        elif name == "stable":
            action.add_argument("revision")
            action.add_argument("--resolves", action="append", default=[])
        elif name == "adopt":
            action.add_argument("--check", nargs=argparse.REMAINDER, required=True,
                                help="trusted validator that accepts the proposed pin on stdin")
    direct = argparse.ArgumentParser(add_help=False)
    direct.add_argument("--baseline", type=Path, required=True, nargs=1)
    direct.add_argument("--output", type=Path, required=True)
    direct.add_argument("--context", type=Path, help="identify a resumable study with a JSON file")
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
        if mode == "channel":
            result = _channel(args)
        elif mode in readers:
            path = args["file"]
            raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
            request = load_json(raw)
            result = readers[mode](**request)
            if args.get("html"):
                page = html_report(result)
                with args["html"].open("x", encoding="utf-8") as output:
                    output.write(page)
        else:
            args.pop("exact_stdout")
            if args["context"] is not None:
                args["context"] = load_json(args["context"].read_bytes())
                if not isinstance(args["context"], dict):
                    raise ValueError("Expected a context object")
            if mode == "optimize":
                candidates = [(name, [path]) for name, path in args.pop("candidate")]
                result = optimize(validate=exact_stdout(), candidates=candidates, **args)
            else:
                result = run(validate=exact_stdout(), **args)
        print(json.dumps(result, allow_nan=False, sort_keys=True))
        if mode == "channel":
            return int(result.get("status") in ("failed", "stale", "review")
                       or "review" in result.get("projects", {}).values())
        if mode == "pins":
            return int("review" in result["pins"].values())
        if mode in ("profile", "rank", "history", "describe"):
            return 0
        if mode == "optimize":
            return 0 if result["selected"] != "baseline" else 3
        return {"within_budget": 0, "regression": 1, "invalid": 2, "inconclusive": 3}[result["status"]]
    except (TypeError, ValueError, OSError, OverflowError, RuntimeError) as exc:
        parser.error(str(exc))
