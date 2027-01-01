"""Collect matched rounds from a direct runner or an application adapter."""

from types import SimpleNamespace

from .analysis import CHECKS, SIDES, _count, _fields, _samples, _settings, analyze, schedule

RSS_SCOPES = ("direct_child", "max_rank", "job")


def _assess_pairs(read_pair, *, repeats, warmups, first_measured, policy, wall_limit, rss_limit=None):
    """Read one planned pair at a time, stopping at the first failed check."""
    limits = _settings(repeats, policy, wall_limit, rss_limit)
    if policy == "historical":
        raise ValueError("Matched rounds require a direct comparison policy")
    costs = {side: {key: [] for key in limits} for side in SIDES}
    verdict = "passed"
    for index, order in schedule(repeats, warmups, first_measured):
        trials, outcome = read_pair(index, order)
        if outcome not in CHECKS:
            raise ValueError("Validator must return passed, failed or unresolved")
        if outcome != "passed":
            verdict = outcome
        if outcome == "failed":
            break
        for side in SIDES:
            for key, values in costs[side].items():
                value = getattr(trials[side], key)
                if index < 0:
                    # Only scored samples will be checked by analyze.
                    _samples([value], key)
                else:
                    values.append(value)
    request = dict(**costs, repeats=repeats, policy=policy, wall_limit=wall_limit,
                   rss_limit=rss_limit, validation=verdict)
    result = analyze(**request)
    if verdict == "failed":
        result["failed_round"] = index
    return dict(result, observations=request, warmups=warmups, first_measured=first_measured)


def _layout(record):
    _fields(record, "ranks", "threads", "gpus", "rss_scope")
    _count(record["ranks"])
    _count(record["threads"])
    _count(record["gpus"], 0)
    scope = record["rss_scope"]
    if scope not in RSS_SCOPES or (scope == "direct_child" and record["ranks"] != 1):
        raise ValueError("Invalid host RSS scope for the requested ranks")
    return record


def assess_rounds(*, repeats, warmups, first_measured, policy, wall_limit, rss_limit,
                  layout, work, rounds):
    """Check an adapter's observed layout and work before assessing its paired costs."""
    _layout(layout)
    _count(work)
    if rss_limit is None:
        raise ValueError("Adapter rounds require a host memory budget")
    planned = _count(repeats) + _count(warmups, 0)
    if not isinstance(rounds, (list, tuple)) or not 0 < len(rounds) <= planned:
        raise ValueError("Supply the planned rounds or a prefix ending in failure")

    def read_pair(index, order):
        if index + warmups >= len(rounds):
            raise ValueError("Missing round before validation failed")
        pair = rounds[index + warmups]
        _fields(pair, "index", "order", "validation", *SIDES)
        if (type(pair["index"]) is not int or pair["index"] != index
                or pair["order"] not in (order, list(order))):
            raise ValueError(f"Unexpected index or execution order in round {index}")
        if pair["validation"] == "failed" and len(rounds) < planned and index + warmups != len(rounds) - 1:
            raise ValueError("A partial record must end at the first failed pair")
        trials = {}
        for side in SIDES:
            item = pair[side]
            _fields(item, "layout", "work", "wall_seconds", "peak_rss_bytes")
            if _layout(item["layout"]) != layout or _count(item["work"]) != work:
                raise ValueError(f"Unexpected layout or work for {side} in round {index}")
            trials[side] = SimpleNamespace(**item)
        return trials, pair["validation"]

    result = _assess_pairs(read_pair, repeats=repeats, warmups=warmups, first_measured=first_measured,
                           policy=policy, wall_limit=wall_limit, rss_limit=rss_limit)
    return dict(result, layout=layout, work=work, rss_scope=layout["rss_scope"])
