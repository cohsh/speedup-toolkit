"""Summarize independent benchmark records and render a static history."""

from collections import Counter
from datetime import date
from html import escape
from math import log2
import re

from .analysis import SIDES, _fields, analyze
from .rounds import RSS_SCOPES


_LABEL = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
_REVISION = r"[0-9a-f]{7,64}"
_FIELDS = {"case": _LABEL, "environment": _LABEL, "date": r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
           "baseline_revision": _REVISION, "candidate_revision": _REVISION}


def _record(row):
    optional = ("rss_scope",) if isinstance(row, dict) and "rss_scope" in row else ()
    _fields(row, *_FIELDS, "observations", *optional)
    for field, pattern in _FIELDS.items():
        if not isinstance(row[field], str) or not re.fullmatch(pattern, row[field]):
            raise ValueError(f"Invalid or missing history field {field}")
    date.fromisoformat(row["date"])
    observations = row["observations"]
    if not isinstance(observations, dict):
        raise ValueError("Expected an observations object")
    item = {field: row[field] for field in _FIELDS}
    if observations.get("rss_limit") is not None or optional:
        if row.get("rss_scope") not in RSS_SCOPES:
            raise ValueError("Expected a known RSS scope")
        item["rss_scope"] = row["rss_scope"]
    item["result"] = analyze(**observations)
    return item


def history(*, records):
    """Keep all attempts, newest first, without pooling distinct studies."""
    if not isinstance(records, (list, tuple)) or not records:
        raise ValueError("Expected at least one history record")
    rows = sorted(map(_record, records), key=lambda row: row["date"], reverse=True)
    return dict(counts=dict(Counter(row["result"]["status"] for row in rows)), records=rows)


def _cost(metric, scale=1):
    if not metric:
        return "—"
    values = " → ".join(f'{metric[side]["median"]/scale:.4g} ({metric[side]["mad"]/scale:.3g})'
                        for side in SIDES)
    reversal = " · mixed order" if metric.get("order_reversal") else ""
    return f'{values}<small>{escape(metric["status"])}{reversal}</small>'


def _bar(ratio, span):
    if ratio is None:
        return "—"
    offset = 50 * log2(ratio) / span
    style = f"left:{50 + min(offset, 0):.3f}%;width:{abs(offset):.3f}%"
    color = "slow" if offset < 0 else "fast"
    return f'{ratio:.4g}×<div class="axis"><i class="{color}" style="{style}"></i></div>'


def _row(item, ratio, span):
    result = item["result"]
    metrics = result.get("metrics", {})
    scope = escape(item.get("rss_scope", ""))
    diagnostic = " · diagnostic" if result["diagnostic_only"] and metrics else ""
    revisions = " → ".join(escape(item[f"{side}_revision"]) for side in SIDES)
    return f"""<tr>
<th scope="row">{escape(item["case"])}<small>{escape(item["environment"])}</small></th>
<td>{escape(item["date"])}<small><code>{revisions}</code></small></td>
<td>{escape(result["validation"])}<small>{escape(result["policy"])}{diagnostic}
<br>Planned pairs {result["repeats"]:d}</small></td>
<td>{_cost(metrics.get("wall_seconds"))}</td>
<td>{_cost(metrics.get("peak_rss_bytes"), 2**20)}<small>{scope}</small></td>
<td>{_bar(ratio, span)}</td><td>{escape(result["status"])}</td></tr>"""


def html_report(report):
    """Render a freshly computed history report without external assets."""
    ratios = [None if result["diagnostic_only"] else result["speedup"]
              for result in (item["result"] for item in report["records"])]
    span = max([1] + [abs(log2(value)) for value in ratios if value is not None])
    totals = " · ".join(f"{count:d} {escape(key)}" for key, count in sorted(report["counts"].items()))
    rows = "\n".join(_row(item, ratio, span)
                     for item, ratio in zip(report["records"], ratios, strict=True))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Benchmark history</title>
<style>
body {{font:16px/1.45 system-ui,sans-serif;color:#132d44;margin:3vw}}
h1 {{margin-bottom:0}}
section {{overflow-x:auto}}
table {{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td {{padding:.7em;text-align:left;border-bottom:1px solid #ccd9e4;vertical-align:top}}
thead {{background:#173b51;color:white}}
small {{display:block;color:#46596c;overflow-wrap:anywhere;max-width:24ch}}
.axis {{position:relative;width:10em;background:#e6edf3;height:.65em;margin-top:.4em}}
.axis:after {{content:"";position:absolute;left:50%;height:100%;border-left:1px solid #132d44}}
i {{position:absolute;height:100%}} .fast {{background:#007567}} .slow {{background:#c14d20}}
</style></head><body>
<h1>Benchmark history</h1><strong>{totals}</strong>
<p>Medians run from baseline to candidate with median absolute deviations in parentheses.
Speedup uses a common logarithmic scale
centered at 1×. Bars extend left for slowdowns and right for gains.
Invalid and diagnostic comparisons have no bar.</p>
<section><table><thead><tr><th>Case / environment</th><th>Date / revisions</th>
<th>Validation / policy</th><th>Wall (s)</th><th>Peak RSS (MiB)</th>
<th>Speedup</th><th>Decision</th></tr></thead><tbody>
{rows}
</tbody></table></section></body></html>
"""
