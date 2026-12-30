"""Private coordination of shared fixes and independently tested consumer updates."""

from contextlib import contextmanager
from pathlib import Path
import re

from .analysis import _LABEL, _name
from .dependency import _status, _valid, release
from .storage import _fingerprint, _locked, _read, _write, _write_json, load_json


def _label(value):
    if not re.fullmatch(_LABEL, _name(value)):
        raise ValueError("Expected a short identifier")
    return value


def _version(pin):
    return tuple(int(part) for part in pin["version"].split("."))


def _observe(path, stable):
    try:
        if (path.is_symlink() or not path.parent.is_dir() or path.parent.resolve() != path.parent
                or (path.exists() and not path.is_file())):
            return "review", None
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return "missing", None
        pin = load_json(raw)
        if not _valid(pin):
            return "review", None
        if stable is None:
            return "waiting", raw
        status = _status(pin, stable)
        if status == "pending":
            older = _version(pin) < _version(stable) and pin["revision"] != stable["revision"]
            status = "update" if older else "review"
        return status, raw
    except (ValueError, OSError, RuntimeError):
        return "review", None


class Channel:
    """Share a private directory among trusted agents on a single machine."""

    def __init__(self, directory):
        self.directory = Path(directory).absolute()

    @contextmanager
    def _state(self):
        with _locked(self.directory, wait=True) as folder:
            path = folder / "channel.json"
            state = _read(path) if path.exists() else dict(stable=None, projects={}, feedback={})
            before = _fingerprint(state)
            yield state
            if _fingerprint(state) != before:
                _write(path, state)

    def register(self, project, pin):
        """Register one development declaration, including a planned first adoption."""
        path = Path(pin).absolute()
        if path.name != "speedup-toolkit.json" or path.is_symlink():
            raise ValueError("Expected a speedup-toolkit.json file")
        location = str(path.parent.resolve() / path.name)
        with self._state() as state:
            projects = state["projects"]
            if _label(project) in projects:
                if projects[project] != location:
                    raise ValueError("Project already has a different declaration")
            elif location in projects.values():
                raise ValueError("Declaration already registered")
            projects[project] = location
        return dict(project=project)

    @staticmethod
    def _path(state, project):
        if _label(project) not in state["projects"]:
            raise ValueError("Register the consumer first")
        return Path(state["projects"][project])

    def feedback(self, project, case):
        """Report an approved regression case once and merge additional reporters."""
        with self._state() as state:
            self._path(state, project)
            item = state["feedback"].setdefault(_label(case), dict(reporters=[], fixed_in=None))
            item["reporters"] = sorted(set(item["reporters"]) | {project})
            return dict(case=case, **item)

    def stable(self, revision, *, resolves=()):
        """Record this installation after verifying publication of the stable revision."""
        target = dict(release(), revision=revision)
        if not _valid(target) or revision == "0" * 40 or isinstance(resolves, str):
            raise ValueError("Expected a published revision and a sequence of case IDs")
        with self._state() as state:
            prior = state["stable"]
            if prior and _status(prior, target) != "current":
                if _version(prior) >= _version(target) or prior["revision"] == revision:
                    raise ValueError("A changed release requires a higher version and new revision")
            for case in resolves:
                if _label(case) not in state["feedback"]:
                    raise ValueError("Unknown feedback case")
                item = state["feedback"][case]
                if item["fixed_in"] is None:
                    item["fixed_in"] = target
            state["stable"] = target
        return target

    def updates(self):
        """Compare actual consumer files with the last verified stable announcement."""
        with self._state() as state:
            paths = state["projects"]
        return dict(stable=state["stable"], feedback=state["feedback"],
                    projects={name: _observe(Path(path), state["stable"])[0]
                              for name, path in paths.items()})

    def adopt(self, project, validate):
        """Update one idle development pin after a trusted, isolated compatibility test."""
        with self._state() as state:
            path = self._path(state, project)
            target = state["stable"]
        if target is None:
            raise ValueError("No stable release announced")
        with _locked(self.directory / ("test-" + project)):
            status, original = _observe(path, target)
            if status in ("current", "review"):
                return dict(project=project, status=status)
            if _status(target, release()) != "current":
                raise ValueError("Run compatibility checks with the announced toolkit")
            if validate(dict(target)) is not True:
                return dict(project=project, status="failed")
            with self._state() as latest:
                if (latest["stable"] != target or self._path(latest, project) != path
                        or _observe(path, target) != (status, original)
                        or _status(target, release()) != "current"):
                    return dict(project=project, status="stale")
                _write_json(path, target, indent=2)
            return dict(project=project, status="updated")
