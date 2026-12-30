"""Run trusted commands in isolated working directories on a single host."""

from contextlib import nullcontext
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns

from .analysis import CHECKS, SIDES, _count, _fields, _name, _positive
from .dependency import release
from .profile import profile
from .rounds import _assess_pairs
from .storage import _attempt, _digest, _locked, _read, _write, _snapshot, _fingerprint


@dataclass(frozen=True)
class Trial:
    directory: Path
    wall_seconds: float
    peak_rss_bytes: int
    exit_code: int

    @property
    def stdout(self):
        return self.directory / "stdout"


def _measure(argv, directory):
    directory.mkdir(mode=0o700)
    with (directory / "stdout").open("xb") as out, (directory / "stderr").open("xb") as err:
        start = monotonic_ns()
        with subprocess.Popen(argv, cwd=directory, stdin=subprocess.DEVNULL,
                              stdout=out, stderr=err) as process:
            _, status, usage = os.wait4(process.pid, 0)
            elapsed = monotonic_ns() - start
            process.returncode = os.waitstatus_to_exitcode(status)
    unit = 1 if sys.platform == "darwin" else 1024
    return Trial(directory, elapsed / 1e9, usage.ru_maxrss * unit, process.returncode)


def exact_stdout():
    """Require one stable, nonempty output across all warmups and scored pairs."""
    expected = None

    def check(baseline, candidate):
        nonlocal expected
        if not baseline.stdout.stat().st_size:
            return "failed"
        actual = _digest(baseline.stdout)
        if expected is None:
            expected = actual
        return "passed" if expected == actual == _digest(candidate.stdout) else "failed"

    return check


def _command(args):
    if not isinstance(args, (list, tuple)) or not args:
        raise ValueError("Each command must be a nonempty argument list")
    # Preserve the launcher's name when a symlink selects a virtual environment.
    exe = Path(args[0]).absolute()
    if not exe.is_file() or not os.access(exe, os.X_OK):
        raise ValueError("Expected an executable file")
    return (exe, *args[1:])


def _validate_context(context):
    _fields(context, "input", "environment", "work", "validator", "session")
    for name, value in context.items():
        if name == "work":
            _count(value)
        else:
            _name(value)


def _checkpoint(root, context, commands, identities, plan):
    _validate_context(context)
    argv = {side: list(map(os.fsdecode, args)) for side, args in commands.items()}
    key = _fingerprint([release(), context, argv, identities, plan])
    record = root / "study.json"
    if record.exists():
        state = _read(record)
        if state["key"] != key:
            raise ValueError("Study identity changed. Use a fresh output directory")
    else:
        if any(item.name != "lock" for item in root.iterdir()):
            raise ValueError("Expected a new or checkpointed study")
        state = dict(key=key, pairs={})
        _write(record, state)
    return record, state


def run(*, baseline, candidate, output, validate, repeats, warmups, first_measured,
        policy, wall_limit, rss_limit=None, context=None):
    """Measure trusted commands, optionally resuming a private, identified study."""
    if not callable(validate):
        raise ValueError("Direct runs need a validation callback")
    if sys.platform not in ("linux", "darwin") or not hasattr(os, "wait4"):
        raise OSError("Process measurement requires Linux or macOS with wait4")
    commands = dict(baseline=_command(baseline), candidate=_command(candidate))
    identities = {side: _digest(args[0]) for side, args in commands.items()}
    plan = dict(repeats=repeats, warmups=warmups, first_measured=first_measured,
                policy=policy, wall_limit=wall_limit, rss_limit=rss_limit)
    root = Path(output).absolute()
    counts = dict(measured_pairs=0, reused_pairs=0)
    state = None

    def versions():
        return [(s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
                for s in (args[0].stat() for args in commands.values())]

    def read_pair(index, order):
        nonlocal state, record
        if state is None:
            if context is None:
                root.mkdir(mode=0o700)
                state = {"pairs": {}}
            else:
                record, state = _checkpoint(root, context, commands, identities, plan)
        previous = state["pairs"].get(str(index))
        if previous:
            folder = _attempt(root, previous["attempt"])
            if _snapshot(folder) != previous["files"]:
                raise ValueError("Stored trial files changed")
        else:
            folder = root if context is None else _attempt(root)
        trials = {}
        for side in order:
            directory = folder / f"round-{index}-{side}"
            if previous:
                trial = Trial(directory, **previous["trials"][side])
            else:
                trial = _measure(commands[side], directory)
            if trial.exit_code:
                if context is not None:
                    _write(folder / "failure.json", dict(side=side, index=index, exit_code=trial.exit_code))
                raise RuntimeError(f"{side} exited with {trial.exit_code} in round {index}")
            trials[side] = trial
        outcome = validate(*(trials[side] for side in SIDES))
        if previous:
            if outcome != previous["validation"]:
                raise ValueError("Stored validation did not reproduce")
            counts["reused_pairs"] += 1
        else:
            if context is not None and outcome in CHECKS:
                if versions() != initial:
                    raise ValueError("Executable changed during a pair")
                costs = {side: dict(wall_seconds=t.wall_seconds, peak_rss_bytes=t.peak_rss_bytes,
                                    exit_code=t.exit_code) for side, t in trials.items()}
                state["pairs"][str(index)] = dict(attempt=folder.name, validation=outcome,
                                                  trials=costs, files=_snapshot(folder))
                _write(record, state)
            counts["measured_pairs"] += 1
        return trials, outcome

    record = None
    initial = versions()
    with _locked(root) if context is not None else nullcontext():
        result = _assess_pairs(read_pair, **plan)
        if any(_digest(commands[side][0]) != digest for side, digest in identities.items()):
            raise ValueError("Executable changed during the study")
    return dict(result, executable_sha256=identities, rss_scope="direct_child", **counts)


def optimize(*, baseline, candidates, output, validate, min_speedup, **settings):
    """Screen an ordered sequence of proposed commands against the incumbent."""
    iterator = iter(candidates)

    def propose(*_):
        try:
            name, argv = next(iterator)
        except StopIteration:
            return None
        return name, argv

    result = _search(baseline, propose, output, validate, min_speedup, settings)
    if not result["attempts"]:
        raise ValueError("Supply at least one candidate")
    return result


def explore(*, baseline, inspect_stages, implement, output, validate, min_speedup, max_attempts,
            **settings):
    """Reprofile accepted builds and request the best remaining change from a project adapter."""
    _count(max_attempts)
    stages = None
    proposals = []

    def propose(incumbent, command, attempts):
        nonlocal stages
        if len(attempts) >= max_attempts:
            return None
        if not attempts or attempts[-1]["promote"]:
            stages = inspect_stages(incumbent, command)
        attempted = stages.get("attempted", ())
        if not isinstance(attempted, (list, tuple)):
            raise ValueError("Expected attempted IDs")
        tried = [*attempted, *(row["candidate"] for row in attempts)]
        plan = profile(**dict(stages, attempted=tried))
        if not plan["ranked"]:
            return None
        choice = plan["ranked"][0]
        proposals.append(choice)
        return choice["id"], implement(incumbent, command, dict(choice))

    result = _search(baseline, propose, output, validate, min_speedup, settings)
    for attempt, choice in zip(result["attempts"], proposals):
        attempt["proposal"] = choice
    return result


def _search(baseline, propose, output, validate, min_speedup, settings):
    if _positive(min_speedup) <= 1:
        raise ValueError("A promotion requires a minimum speedup greater than one")
    command = _command(baseline)
    original = _digest(command[0])
    incumbent = "baseline"
    context = settings.get("context")
    if context is not None:
        _validate_context(context)
    root = Path(output).absolute()
    root.mkdir(mode=0o700, exist_ok=context is not None)
    seen = {incumbent}
    attempts = []
    while True:
        proposal = propose(incumbent, command, attempts)
        if proposal is None:
            break
        name, trial = proposal
        if _name(name) in seen:
            raise ValueError("Candidate IDs must be distinct, nonempty strings")
        seen.add(name)
        if context is not None:
            session = _fingerprint([_name(context["session"]), incumbent, name, min_speedup])
            settings["context"] = dict(context, session=session)
        trial = _command(trial)
        if _digest(command[0]) != original:
            raise ValueError("Incumbent changed between comparisons")
        report = run(baseline=command, candidate=trial, validate=validate,
                     output=root / str(len(attempts) + 1), **settings)
        accept = (trial != command and report["status"] == "within_budget"
                  and report["speedup"] >= min_speedup)
        attempts.append(dict(baseline=incumbent, candidate=name, promote=accept, result=report))
        if accept:
            incumbent, command = name, trial
            original = report["executable_sha256"]["candidate"]
    return dict(selected=incumbent, attempts=attempts, min_speedup=min_speedup)
