"""Private, integrity-checked records for trusted local development work."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, mkdtemp

from .analysis import _count, _fields, _name


def _digest(path):
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return data


def load_json(raw):
    """Decode JSON text, rejecting duplicate keys and nonstandard numbers."""
    def invalid(value):
        raise ValueError("Nonfinite JSON number")

    return json.loads(raw, object_pairs_hook=_unique, parse_constant=invalid)


def _fingerprint(data):
    encoded = json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return sha256(encoded.encode()).hexdigest()


def _snapshot(directory, pattern="*"):
    files = {}
    for path in directory.rglob(pattern):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("Reusable outputs must contain ordinary files and directories")
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = _digest(path)
    return _fingerprint(files)


@contextmanager
def _locked(directory, *, wait=False):
    import fcntl

    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise ValueError("Use a private cache directory")
    with (directory / "lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield directory


def _write_json(path, record, *, indent=None):
    stream = NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with stream:
            json.dump(record, stream, allow_nan=False, indent=indent)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stream.name, path)
    finally:
        Path(stream.name).unlink(missing_ok=True)


def _write(path, data):
    _write_json(path, dict(data=data, digest=_fingerprint(data)))


def _read(path):
    record = load_json(path.read_bytes())
    _fields(record, "digest", "data")
    if record["digest"] != _fingerprint(record["data"]):
        raise ValueError("Stored record changed")
    return record["data"]


def _validate_context(context):
    _fields(context, "input", "environment", "work", "validator", "session")
    for name, value in context.items():
        if name == "work":
            _count(value)
        else:
            _name(value)


def _checkpoint(root, kind, context, identity, *, resume=None, **initial):
    """Open an identified record under the caller's exclusive directory lock."""
    from .dependency import release

    _validate_context(context)
    key = _fingerprint([release(), context, *identity])
    record = root / (kind + ".json")
    if record.is_symlink():
        raise ValueError("Expected an ordinary checkpoint file")
    if record.exists():
        if resume is False:
            raise ValueError("Use resume=True to continue a recorded batch")
        state = _read(record)
        if state["key"] != key:
            raise ValueError("Study identity changed. Use a fresh output directory")
    else:
        if resume is True or any(item.name != "lock" for item in root.iterdir()):
            raise ValueError("Expected a new or checkpointed study")
        state = dict(key=key, **initial)
        _write(record, state)
    return record, state


def _attempt(root, name=None):
    if name is None:
        return Path(mkdtemp(prefix="attempt-", dir=root))
    if not name.startswith("attempt-") or Path(name).name != name:
        raise ValueError("Invalid stored attempt")
    path = root / name
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Missing or changed attempt")
    return path


def cached_build(*, cache, source, recipe, toolchain, dependencies, build):
    """Prepare a self-contained executable named program once per declared build identity."""
    key = _fingerprint([_name(x) for x in (source, recipe, toolchain, dependencies)])
    root = Path(cache).absolute()
    root.mkdir(mode=0o700, exist_ok=True)
    with _locked(root / key, wait=True) as entry:
        record = entry / "build.json"
        reuse = record.exists()
        previous = _read(record) if reuse else {}
        folder = _attempt(entry, previous.get("attempt"))
        if not reuse:
            build(folder)
        executable = folder / "program"
        if not executable.is_file() or not os.access(executable, os.X_OK) or executable.is_symlink():
            raise ValueError("Build must produce an executable file named program")
        evidence = dict(key=key, attempt=folder.name, sha256=_digest(executable))
        if reuse:
            if previous != evidence:
                raise ValueError("Cached executable changed")
        else:
            _write(record, evidence)
        return dict(executable=executable, reused=reuse, sha256=evidence["sha256"], key=key)
