"""One report publication path for the CLI, the desktop and stored revisions."""

from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass, replace
from pathlib import Path

from rowvista.diff import CHANGES, compare
from rowvista.files import Problem, new_outputs, stage
from rowvista.policy import Policy
from rowvista.report import json_report, markdown, render
from rowvista.store import History, connection


@dataclass(frozen=True)
class Files:
    before: Path
    after: Path
    headers: tuple[list[str], list[str]] | None = None


@dataclass(frozen=True)
class Revisions:
    store: Path
    left: str
    right: str


def review(
    source: Files | Revisions, rules: Policy, outputs: dict[str, Path], *, limit: int = 100
) -> dict:
    if not 0 <= limit <= 10000:
        raise Problem("--limit must be between 0 and 10000")
    store = source.store if isinstance(source, Revisions) else None
    with new_outputs(outputs) as pending, connection(store) as db, ExitStack() as stack:
        if isinstance(source, Files):
            before = stage(db, "baseline", source.before, rules.keys)
            after = stage(db, "incoming", source.after, rules.keys)
            if source.headers is not None and source.headers != (before.columns, after.columns):
                raise Problem("input header changed after selection, please reopen both files")
        else:
            history = History(db)
            keys = history.keys()
            if rules.keys and rules.keys != keys:
                raise Problem("policy key differs from history key")
            rules = replace(rules, keys=keys)
            a, b = history.resolve(source.left), history.resolve(source.right)
            before = history.materialize(a, "baseline")
            after = history.materialize(b, "incoming")
        stream = None
        if "events" in pending:
            stream = stack.enter_context(
                pending["events"].open("w", encoding="utf-8", newline="\n")
            )
        report = compare(db.execute(CHANGES), before, after, rules, limit=limit, stream=stream)
        if isinstance(source, Revisions):
            report["range"] = [a, b]
            report["versions"] = history.revisions()
        for name, fn in (("html", render), ("json", json_report), ("markdown", markdown)):
            if name in pending:
                pending[name].write_text(fn(report), encoding="utf-8", newline="\n")
    return report
