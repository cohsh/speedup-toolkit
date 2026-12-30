"""Assess one fixed workload from matched repetitions or a stored control."""

from math import isfinite
from statistics import median

_LABEL = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
SIDES = ("baseline", "candidate")
CHECKS = ("passed", "failed", "unresolved")
POLICIES = ("paired", "median", "historical")


def _fields(record, *keys):
    if not isinstance(record, dict) or record.keys() != set(keys):
        raise ValueError("Expected exactly these fields: " + ", ".join(keys))


def _name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected a nonempty name")
    return value


def _count(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"Expected an integer of at least {minimum}")
    return value


def _positive(value):
    try:
        if type(value) in (int, float) and value > 0 and isfinite(value):
            return value
    except OverflowError:
        pass
    raise ValueError("Expected a finite positive measurement or limit")


def _ratio(numerator, denominator):
    return _positive(numerator / denominator)


def schedule(repeats, warmups, first_measured):
    """Yield signed round indices and side order. Negative indices are warmups."""
    _count(repeats)
    _count(warmups, 0)
    if first_measured not in SIDES:
        raise ValueError("Choose the side starting the first scored round")
    order = SIDES if first_measured == SIDES[0] else SIDES[::-1]
    return ((i, order if i % 2 == 0 else order[::-1]) for i in range(-warmups, repeats))


def _samples(values, key="measurement", count=None, *, allow_missing=False):
    if not isinstance(values, (tuple, list)) or not values:
        raise ValueError(f"Expected a nonempty array for {key}")
    if count is not None and len(values) != count:
        raise ValueError(f"Expected {count} scored values for {key}")
    for value in values:
        if allow_missing and (value is None or (type(value) in (int, float) and value == 0)):
            continue
        _positive(value)
        if key == "peak_rss_bytes":
            _count(value)
    return values


def summarize(values, *, allow_missing=False):
    """Summarize positive costs, optionally permitting zero and missing observations."""
    if type(allow_missing) is not bool:
        raise ValueError("Expected a boolean for allow_missing")
    return _summary(_samples(values, allow_missing=allow_missing))


def _summary(values):
    if None in values:
        return None
    middle = median(values)
    if middle != 0:
        _positive(middle)
    return dict(min=min(values), median=middle, max=max(values),
                mad=median(abs(value - middle) for value in values))


def combine(statuses):
    """Preserve invalid and regressed cases when combining cost decisions."""
    levels = ("invalid", "regression", "inconclusive", "within_budget")
    seen = set(statuses)
    if not seen or seen.difference(levels):
        raise ValueError("Expected one or more known cost decisions")
    return next(level for level in levels if level in seen)


def compare_metric(baseline, candidate, *, policy, limit, all_pairs=False):
    """Assess a single positive cost series, optionally exposing historical ratios."""
    if policy not in POLICIES or (all_pairs and policy != "historical"):
        raise ValueError("Choose a known policy and reserve all_pairs for historical costs")
    return _metric(baseline, candidate, policy, _positive(limit), all_pairs)


def describe_pairs(baseline, candidate):
    """Describe matched costs without a budget, keeping zero and missing stage values."""
    return _metric(baseline, candidate, policy=None, limit=None)


def _metric(base, trial, policy, limit, all_pairs=False, *, key="measurement", repeats=None):
    describe = policy is None
    _samples(base, key, repeats, allow_missing=describe)
    _samples(trial, key, len(base), allow_missing=describe)
    a, b = _summary(base), _summary(trial)
    if describe and any(side is None or side["min"] == 0 for side in (a, b)):
        return dict(baseline=a, candidate=b, candidate_over_baseline=None,
                    baseline_over_candidate=None, order_reversal=None,
                    paired_baseline_over_candidate=None)
    cost = _ratio(b["median"], a["median"])
    report = dict(baseline=a, candidate=b, candidate_over_baseline=cost,
                  baseline_over_candidate=_ratio(a["median"], b["median"]))
    if not describe:
        report["limit"] = limit
    if policy == "historical":
        # Positive measurements let us bound all combinations in linear time.
        low, high = _ratio(b["min"], a["max"]), _ratio(b["max"], a["min"])
        if all_pairs:
            report["historical_candidate_over_baseline"] = [_ratio(y, x) for x in base for y in trial]
    else:
        # Compute the requested direction directly to avoid reciprocal rounding.
        numerator, denominator = (base, trial) if describe else (trial, base)
        ratios = [_ratio(x, y) for x, y in zip(numerator, denominator)]
        low, high = min(ratios), max(ratios)
        report["order_reversal"] = low < 1 < high
        if describe:
            report["paired_baseline_over_candidate"] = _summary(ratios)
            return report
        report["paired_candidate_over_baseline"] = ratios
        if policy == "median":
            low = high = cost
    if high <= limit:
        verdict = "within_budget"
    elif low > limit:
        verdict = "regression"
    else:
        verdict = "inconclusive"
    report.update(status=verdict, decision_range=[low, high])
    return report


def _settings(repeats, policy, wall_limit, rss_limit):
    _count(repeats)
    if policy not in POLICIES:
        raise ValueError("Unknown budget policy")
    limits = {"wall_seconds": _positive(wall_limit)}
    if rss_limit is not None:
        limits["peak_rss_bytes"] = _positive(rss_limit)
    return limits


def analyze(*, baseline, candidate, repeats, policy, validation, wall_limit, rss_limit=None):
    """Compare already scored observations with explicit science and cost decisions."""
    limits = _settings(repeats, policy, wall_limit, rss_limit)
    if validation not in CHECKS:
        raise ValueError("Unknown validation status")
    result = dict(repeats=repeats, policy=policy, validation=validation,
                  diagnostic_only=policy == "historical" or validation != "passed")
    if validation == "failed":
        return dict(result, status="invalid")
    for side in (baseline, candidate):
        _fields(side, *limits)
    metrics = {}
    for key, limit in limits.items():
        metrics[key] = _metric(baseline[key], candidate[key], policy, limit, key=key, repeats=repeats)
    statuses = [value["status"] for value in metrics.values()]
    if result["diagnostic_only"]:
        statuses.append("inconclusive")
    status = combine(statuses)
    result.update(status=status, metrics=metrics,
                  speedup=metrics["wall_seconds"]["baseline_over_candidate"])
    if "peak_rss_bytes" in metrics:
        result["rss_change_fraction"] = metrics["peak_rss_bytes"]["candidate_over_baseline"] - 1
    return result
