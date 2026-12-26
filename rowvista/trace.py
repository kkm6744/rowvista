"""Trace one exact key without materializing any other row."""

from __future__ import annotations

import json
from pathlib import Path

from rowvista.diff import field_changes
from rowvista.files import Problem, check_names
from rowvista.policy import Policy, no_duplicates
from rowvista.store import History


def read_key(pairs: list[list[str]] | None, source: Path | None) -> dict:
    if source:
        return json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=no_duplicates)
    return no_duplicates(pairs or [])


def trace_key(history: History, identity: dict, mask: list[str]) -> dict:
    keys = history.keys()
    check_names(mask, "mask")
    rules = Policy.load(None, keys=keys, mask=mask)
    events = []
    known = set(keys)
    for rev, old, new in history.transitions(identity):
        left, right = old or {}, new or {}
        known.update(left)
        known.update(right)
        cols = sorted((set(left) | set(right)) - set(keys))
        fields = [k for k in cols if left.get(k) != right.get(k)]
        kind = "added" if old is None else "removed" if new is None else "changed"
        events.append(
            {"revision": rev, "kind": kind, "fields": field_changes(left, right, fields, rules)}
        )
    if not events:
        raise Problem("key not found in this history")
    if rules.mask - known:
        raise Problem("mask column absent from all versions of this key")
    return {
        "format": "rowvista/trace-1",
        "key": {k: rules.show(k, identity[k]) for k in keys},
        "mask": sorted(rules.mask),
        "events": events,
    }
