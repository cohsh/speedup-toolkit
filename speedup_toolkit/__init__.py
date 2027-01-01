"""Measure and assess candidate changes to scientific software."""

from .analysis import analyze, combine, compare_metric, describe_pairs, schedule, summarize
from .batch import batch
from .channel import Channel
from .dependency import __version__, check_pins, release, require_pin
from .history import history, html_report
from .profile import profile, rank_profiles
from .rounds import assess_rounds
from .runner import Trial, exact_stdout, explore, optimize, run
from .storage import cached_build, load_json

__all__ = [
    "Channel", "Trial", "__version__", "analyze", "assess_rounds", "batch", "cached_build", "check_pins",
    "combine", "compare_metric", "describe_pairs", "exact_stdout", "explore", "history", "html_report",
    "load_json", "optimize", "profile", "rank_profiles", "release", "require_pin", "run", "schedule", "summarize",
]
