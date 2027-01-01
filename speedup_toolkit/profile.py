"""Rank one-stage experiments from aligned elapsed-time samples."""

from math import fsum

from .analysis import _count, _fields, _name, _positive, _ratio, summarize


def _plan(proposals, attempted):
    if not all(isinstance(items, (list, tuple)) for items in (proposals, attempted)):
        raise ValueError("Supply arrays of proposals and attempted IDs")
    tried = {_name(name) for name in attempted}
    seen = set()
    for proposal in proposals:
        _fields(proposal, "id", "stage", "method", "stage_speedup")
        name = _name(proposal["id"])
        _name(proposal["stage"])
        _name(proposal["method"])
        if name in seen or _positive(proposal["stage_speedup"]) <= 1:
            raise ValueError("Use a unique ID and stage speedup above one")
        seen.add(name)
    return tried


def _order(rows):
    return sorted(rows, key=lambda row: (-row["estimated_speedup"], row["id"]))


def _rank(stages, proposals, tried):
    ranked = []
    for proposal in proposals:
        stage = proposal["stage"]
        if stage not in stages:
            raise ValueError("Use a measured stage")
        if proposal["id"] not in tried:
            factor = proposal["stage_speedup"]
            fraction = stages[stage]["wall_fraction"]["median"]
            estimate = _ratio(factor, (1 - fraction) * factor + fraction)
            ranked.append(dict(proposal, estimated_speedup=estimate))
    return _order(ranked)


def _selection(ranked):
    return dict(ranked=ranked, next_candidate=ranked[0]["id"] if ranked else None)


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
    ranked = _rank(report, proposals, _plan(proposals, attempted))
    return dict(diagnostic_only=True, repeats=repeats, wall_seconds=wall, stages=report,
                bottleneck=largest, **_selection(ranked))


def _median(summary, upper=None):
    _fields(summary, "min", "median", "max", "mad")
    low, middle, high = (_positive(summary[k]) for k in ("min", "median", "max"))
    mad = summary["mad"]
    if (not low <= middle <= high or (upper is not None and high > upper)
            or type(mad) not in (int, float) or not 0 <= mad <= high-low):
        raise ValueError("Invalid timing summary")
    return middle


def rank_profiles(*, cases, proposals, attempted=()):
    """Rank a new plan from saved case profiles using summed median wall times."""
    if not isinstance(cases, dict) or not cases:
        raise ValueError("Supply named case profiles")
    tried = _plan(proposals, attempted)
    reports, walls, changes = {}, {}, {}
    measured = set()
    for key, case in cases.items():
        _name(key)
        if not isinstance(case, dict):
            raise ValueError("Expected a case profile or an exclusion reason")
        if "reason" in case:
            _fields(case, "reason")
            reports[key] = dict(reason=_name(case["reason"]))
            continue
        stages = case.get("stages")
        if case.get("diagnostic_only") is not True or not isinstance(stages, dict) or not stages:
            raise ValueError("Expected a diagnostic profile with stages")
        _count(case.get("repeats"), 2)
        walls[key] = _median(case.get("wall_seconds"))
        for stage, data in stages.items():
            _fields(data, "seconds", "wall_fraction")
            _median(data["seconds"])
            _median(data["wall_fraction"], 1)
            measured.add(_name(stage))
        timed = [p for p in proposals if p["stage"] in stages]
        ranked = _rank(stages, timed, tried)
        reports[key] = dict(case, **_selection(ranked),
                            unmeasured=[p["id"] for p in proposals if p["stage"] not in stages])
        for row in ranked:
            changes.setdefault(row["id"], dict(row, cases={}))["cases"][key] = row["estimated_speedup"]

    # An absent timer provides no evidence of a saving. Keep that case's
    # full wall time in the denominator. Never add overlapping intervals.
    total = fsum(walls.values())
    for row in changes.values():
        projected = fsum(wall / row["cases"].get(key, 1) for key, wall in walls.items())
        row["estimated_speedup"] = _ratio(total, projected)
    return dict(diagnostic_only=True, cases=reports, **_selection(_order(changes.values())),
                unmeasured=[p["id"] for p in proposals if p["stage"] not in measured])
