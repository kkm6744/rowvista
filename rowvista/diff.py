"""Keyed comparison with a bounded report sample and an optional complete event stream."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from typing import TextIO

from rowvista.files import Table, pack
from rowvista.policy import Policy

CHANGES = """
SELECT b.k, b.v, i.v FROM baseline b LEFT JOIN incoming i ON i.k=b.k
WHERE i.v IS NULL OR i.v != b.v
UNION ALL
SELECT i.k, NULL, i.v FROM incoming i
WHERE NOT EXISTS (SELECT 1 FROM baseline b WHERE b.k=i.k)
ORDER BY 1
"""


def field_changes(left: dict, right: dict, fields: list[str], rules: Policy) -> list[dict]:
    return [
        {
            "name": c,
            "before": rules.show(c, left[c]) if c in left else None,
            "after": rules.show(c, right[c]) if c in right else None,
        }
        for c in fields
    ]


def compare(
    changes: Iterable[tuple[str, str | None, str | None]],
    before: Table,
    after: Table,
    rules: Policy,
    *,
    limit: int = 100,
    stream: TextIO | None = None,
) -> dict:
    rules.validate(before.columns, after.columns)
    a, b = set(before.columns), set(after.columns)
    common = [c for c in before.columns if c in b and c not in rules.keys and c not in rules.ignore]
    schema = {"added": sorted(b - a - rules.ignore), "removed": sorted(a - b - rules.ignore)}
    totals = {"added": 0, "removed": 0, "changed": 0, "schema": sum(map(len, schema.values()))}
    muted = 0
    per_column = Counter()
    events = []
    for key, old, new in changes:
        left = json.loads(old) if old is not None else {}
        right = json.loads(new) if new is not None else {}
        if old is None or new is None:
            kind = "added" if old is None else "removed"
            fields = [
                c
                for c in (after.columns if old is None else before.columns)
                if c not in rules.keys and c not in rules.ignore
            ]
        else:
            kind = "changed"
            fields = [c for c in common if rules.differs(c, left[c], right[c])]
            if not fields:
                muted += 1
                continue
            per_column.update(fields)
        totals[kind] += 1
        keep = totals[kind] <= limit
        if not keep and stream is None:
            continue
        identity = {c: rules.show(c, v) for c, v in zip(rules.keys, json.loads(key), strict=True)}
        changes = field_changes(left, right, fields, rules)
        event = {"kind": kind, "key": identity, "fields": changes}
        if keep:
            events.append(event)
        if stream is not None:
            stream.write(pack(event) + "\n")
    above = sorted(k for k, n in rules.limits.items() if totals[k] > n)
    row_changes = totals["added"] + totals["removed"] + totals["changed"]
    totals["same"] = before.count - totals["removed"] - totals["changed"]
    return {
        "format": "rowvista/1",
        "before": {"rows": before.count, "columns": before.columns},
        "after": {"rows": after.count, "columns": after.columns},
        "counts": totals,
        "suppressed": muted,
        "schema": schema,
        "by_column": dict(per_column),
        "policy": rules.public(),
        "exceeded": above,
        "sample_limit": limit,
        "truncated": row_changes > len(events),
        "events": events,
        "versions": [],
        "range": [],
    }
