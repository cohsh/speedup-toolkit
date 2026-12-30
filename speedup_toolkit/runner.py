"""Run trusted commands in isolated working directories on a single host."""

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns

from .analysis import CHECKS, SIDES, _positive, _settings, analyze, schedule


@dataclass(frozen=True)
class Trial:
    directory: Path
    wall_seconds: float
    peak_rss_bytes: int
    exit_code: int

    @property
    def stdout(self):
        return self.directory / "stdout"


def _digest(path):
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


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


def _workspace(output):
    root = Path(output).absolute()
    root.mkdir(mode=0o700, exist_ok=False)
    return root


def _command(args):
    if not isinstance(args, (list, tuple)) or not args:
        raise ValueError("Each command must be a nonempty argument list")
    # Preserve the launcher's name when a symlink selects a virtual environment.
    exe = Path(args[0]).absolute()
    if not exe.is_file() or not os.access(exe, os.X_OK):
        raise ValueError("Expected an executable file")
    return (exe, *args[1:])


def run(*, baseline, candidate, output, validate, repeats, warmups, first_measured,
        policy, wall_limit, rss_limit=None):
    """Measure two argv sequences and check every pair, including warmups."""
    metrics = _settings(repeats, policy, wall_limit, rss_limit)
    if policy == "historical" or not callable(validate):
        raise ValueError("Direct runs need a direct policy and a validation callback")
    if sys.platform not in ("linux", "darwin") or not hasattr(os, "wait4"):
        raise OSError("Process measurement requires Linux or macOS with wait4")
    commands = dict(baseline=_command(baseline), candidate=_command(candidate))
    plan = schedule(repeats, warmups, first_measured)
    root = _workspace(output)
    identities = {side: _digest(args[0]) for side, args in commands.items()}
    costs = {side: {key: [] for key in metrics} for side in SIDES}
    verdict = "passed"
    for index, order in plan:
        trials = {}
        for side in order:
            trial = _measure(commands[side], root / f"round-{index}-{side}")
            if trial.exit_code:
                raise RuntimeError(f"{side} exited with {trial.exit_code} in round {index}")
            trials[side] = trial
            if index >= 0:
                for key in metrics:
                    costs[side][key].append(getattr(trial, key))
        outcome = validate(*(trials[side] for side in SIDES))
        if outcome not in CHECKS:
            raise ValueError("Validator must return passed, failed or unresolved")
        if outcome == "failed":
            return dict(status="invalid", validation=outcome, failed_round=index)
        if outcome == "unresolved":
            verdict = outcome
    if any(_digest(commands[side][0]) != digest for side, digest in identities.items()):
        raise ValueError("Executable changed during the study")
    request = dict(**costs, repeats=repeats, policy=policy, wall_limit=wall_limit,
                   rss_limit=rss_limit, validation=verdict)
    return dict(**analyze(**request), observations=request, warmups=warmups,
                first_measured=first_measured, executable_sha256=identities,
                rss_scope="direct_child")


def optimize(*, baseline, candidates, output, validate, min_speedup, **settings):
    """Screen an ordered sequence of proposed commands against the incumbent."""
    if _positive(min_speedup) <= 1:
        raise ValueError("A promotion requires a minimum speedup greater than one")
    command = _command(baseline)
    original = _digest(command[0])
    incumbent = "baseline"
    root = _workspace(output)
    seen = {incumbent}
    attempts = []
    for number, (name, trial) in enumerate(candidates, start=1):
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError("Candidate IDs must be distinct, nonempty strings")
        seen.add(name)
        trial = _command(trial)
        if _digest(command[0]) != original:
            raise ValueError("Incumbent changed between comparisons")
        report = run(baseline=command, candidate=trial, validate=validate,
                     output=root / str(number), **settings)
        accept = report["status"] == "within_budget" and report["speedup"] >= min_speedup
        attempts.append(dict(baseline=incumbent, candidate=name, promote=accept, result=report))
        if accept:
            incumbent, command = name, trial
            original = report["executable_sha256"]["candidate"]
    if not attempts:
        raise ValueError("Supply at least one candidate")
    return dict(selected=incumbent, attempts=attempts, min_speedup=min_speedup)
