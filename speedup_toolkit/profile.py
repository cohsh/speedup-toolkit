"""Rank one-stage experiments from aligned elapsed-time samples."""

from .analysis import _count, _fields, _name, _positive, _ratio, summarize


def _rank(stages, proposals, attempted):
    if not all(isinstance(items, (list, tuple)) for items in (proposals, attempted)):
        raise ValueError("Supply arrays of proposals and attempted IDs")
    tried = {_name(name) for name in attempted}
    seen = set()
    ranked = []
    for proposal in proposals:
        _fields(proposal, "id", "stage", "method", "stage_speedup")
        name = _name(proposal["id"])
        stage = _name(proposal["stage"])
        _name(proposal["method"])
        factor = _positive(proposal["stage_speedup"])
        if name in seen or stage not in stages or factor <= 1:
            raise ValueError("Use a unique ID, measured stage and stage speedup above one")
        seen.add(name)
        if name not in tried:
            fraction = stages[stage]["wall_fraction"]["median"]
            estimate = _ratio(factor, (1 - fraction) * factor + fraction)
            ranked.append(dict(proposal, estimated_speedup=estimate))
    return sorted(ranked, key=lambda row: (-row["estimated_speedup"], row["id"]))


def profile(*, wall_seconds, stages, proposals=(), attempted=()):
    """Identify the largest median elapsed fraction and rank untried hypotheses."""
    wall = summarize(wall_seconds)
    repeats = _count(len(wall_seconds), 2)
    if not isinstance(stages, dict) or not stages:
        raise ValueError("Supply at least one named stage")
    report = {}
    for name, samples in stages.items():
        seconds = summarize(samples)
        if len(samples) != repeats:
            raise ValueError("Supply one stage duration for each total duration")
        fractions = []
        for elapsed, total in zip(samples, wall_seconds):
            if elapsed > total:
                raise ValueError("A stage exceeds its run's wall time")
            fractions.append(elapsed / total)
        report[_name(name)] = dict(seconds=seconds, wall_fraction=summarize(fractions))
    largest = min(report, key=lambda name: (-report[name]["wall_fraction"]["median"], name))
    ranked = _rank(report, proposals, attempted)
    return dict(diagnostic_only=True, repeats=repeats, wall_seconds=wall, stages=report,
                bottleneck=largest, ranked=ranked, next_candidate=ranked[0]["id"] if ranked else None)
