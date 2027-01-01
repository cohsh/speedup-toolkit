"""Check explicit consumer declarations against one local toolkit release."""

from pathlib import Path
import re

from .analysis import _count, _fields, _name
from .storage import _snapshot

__version__ = "0.4.1"


def release():
    """Identify the Python sources in a trusted, unpacked installation."""
    root = Path(__file__).resolve().parent
    if not (root / "__init__.py").is_file():
        raise ValueError("Expected an unpacked package")
    return dict(version=__version__, contract=1, digest=_snapshot(root, "*.py"))


def _valid(pin):
    try:
        _fields(pin, "version", "contract", "digest", "revision")
        _count(pin["contract"])
        return bool(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", _name(pin["version"]))
                    and re.fullmatch(r"[0-9a-f]{64}", _name(pin["digest"]))
                    and re.fullmatch(r"[0-9a-f]{40}", _name(pin["revision"])))
    except ValueError:
        return False


def _status(pin, target):
    if pin is None:
        return "pending"
    if not _valid(pin) or pin["contract"] != target["contract"]:
        return "review"
    same = all(pin[key] == target[key] for key in ("version", "digest"))
    return "current" if same else "pending"


def check_pins(*, pins):
    """Check named consumer pins offline without changing any project."""
    if not isinstance(pins, dict) or not pins:
        raise ValueError("Supply a mapping with at least one consumer")
    target = release()
    statuses = {_name(name): _status(pin, target) for name, pin in pins.items()}
    return dict(release=target, pins=statuses)


def require_pin(pin):
    """Require the consumer's exact package before starting benchmark work."""
    if _status(pin, release()) != "current":
        raise ImportError("Expected the toolkit release pinned by this consumer")
