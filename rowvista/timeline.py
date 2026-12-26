"""Adjacent reviews read only the row lifetimes that start or end at each boundary."""

from dataclasses import replace

from rowvista.diff import compare
from rowvista.files import Problem
from rowvista.policy import Policy
from rowvista.store import History


def timeline(history: History, rules: Policy, *, last=12, limit=100) -> dict:
    if not 2 <= last <= 31 or not 0 <= limit <= 1000:
        raise Problem("timeline requires --last 2..31 and --limit 0..1000")
    keys = history.keys()
    if rules.keys and rules.keys != keys:
        raise Problem("policy key differs from history key")
    rules = replace(rules, keys=keys)
    versions = history.revisions()[-last:]
    if len(versions) < 2:
        raise Problem("timeline requires at least two snapshots")
    reports = []
    left = versions[0]["id"]
    before = history.info(left)
    for item in versions[1:]:
        right = item["id"]
        if right != left + 1:
            raise Problem("incomplete revision sequence")
        after = history.info(right)
        report = compare(history.boundary(right), before, after, rules, limit=limit)
        report["range"] = [left, right]
        reports.append(report)
        left, before = right, after
    return {"format": "rowvista/timeline-1", "versions": versions, "reports": reports}
