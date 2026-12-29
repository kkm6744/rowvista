"""Command-line entry point. Exit 1 is a policy decision, 2 is an operational error."""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
import zlib
from pathlib import Path

from rowvista import __version__
from rowvista.files import Problem, new_outputs
from rowvista.policy import Policy
from rowvista.report import json_report, render, summary
from rowvista.review import Files, Revisions, review
from rowvista.store import History, backup, connection, snapshot
from rowvista.timeline import timeline


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="rowvista", description="Compare and version local CSV and TSV data."
    )
    cli.add_argument("--version", action="version", version=f"RowVista {__version__}")
    commands = cli.add_subparsers(dest="command", required=True)
    pair = commands.add_parser("diff", help="compare two files by key, independent of order")
    pair.add_argument("before", type=Path)
    pair.add_argument("after", type=Path)
    snap = commands.add_parser("snapshot", help="record a new revision in a local history file")
    snap.add_argument("store", type=Path)
    snap.add_argument("source", type=Path)
    snap.add_argument("--label", default="", help="public revision label, also included in reports")
    snap.add_argument(
        "--expect", type=int, help="commit only if current version matches (0 for new)"
    )
    snap.add_argument(
        "--allow-empty", action="store_true", help="allow an empty table with a header"
    )
    for cmd in [pair, snap]:
        cmd.add_argument(
            "--key", action="append", default=[], metavar="COLUMN", help="repeat for composite keys"
        )
    review = commands.add_parser("compare", help="review any two revisions, default prev to latest")
    review.add_argument("store", type=Path)
    review.add_argument("left", nargs="?", default="prev")
    review.add_argument("right", nargs="?", default="latest")
    trend = commands.add_parser("timeline", help="interactive reviews of successive snapshots")
    trend.add_argument("store", type=Path)
    trend.add_argument("--last", type=int, default=12, help="most recent snapshots (2 to 31)")
    for cmd in [pair, review, trend]:
        cmd.add_argument("--policy", type=Path, help="JSON comparison rules and CI limits")
        cmd.add_argument("--ignore", action="append", default=[], metavar="COLUMN")
        cmd.add_argument("--mask", action="append", default=[], metavar="COLUMN")
        cmd.add_argument("--tolerance", action="append", default=[], metavar="COLUMN=DECIMAL")
        cmd.add_argument(
            "--fail-on-change", action="store_true", help="fail on any effective change"
        )
        cmd.add_argument(
            "--limit",
            type=int,
            default=100,
            help="examples per row type (0 to 1000 for timelines, otherwise 0 to 10000)",
        )
        cmd.add_argument("--html", type=Path, help="offline interactive report")
        cmd.add_argument("--json", type=Path, help="versioned summary with a sample of changes")
        if cmd is trend:
            continue
        cmd.add_argument("--events", type=Path, help="complete masked row changes in JSON Lines")
        cmd.add_argument("--markdown", type=Path, help="counts only, suitable for CI summaries")
    history = commands.add_parser("history", help="list revisions and storage activity")
    history.add_argument("store", type=Path)
    history.add_argument("--json", action="store_true")
    trace = commands.add_parser("trace", help="follow one exact key through all revisions")
    trace.add_argument("store", type=Path)
    source = trace.add_mutually_exclusive_group(required=True)
    source.add_argument("--match", nargs=2, action="append", metavar=("COLUMN", "VALUE"))
    source.add_argument("--match-json", type=Path, help="read key values from a JSON object")
    trace.add_argument("--mask", action="append", default=[], metavar="COLUMN")
    trace.add_argument("--json", type=Path, help="save the full trace to a new file")
    restore = commands.add_parser(
        "restore", help="write a revision to a NEW, key-sorted CSV or TSV"
    )
    restore.add_argument("store", type=Path)
    restore.add_argument("revision")
    restore.add_argument("--out", required=True, type=Path)
    copy = commands.add_parser(
        "backup", help="copy all committed revisions to a NEW history and audit it"
    )
    copy.add_argument("store", type=Path)
    copy.add_argument("--out", required=True, type=Path)
    audit = commands.add_parser(
        "audit", help="check database structure, key consistency and row lifetimes"
    )
    audit.add_argument("store", type=Path)
    desktop = commands.add_parser(
        "desktop", help="pick two files and save an offline report (requires Tk)"
    )
    desktop.add_argument("--lang", choices=["en", "zh"], help="interface language")
    demo = commands.add_parser(
        "demo", help="create a synthetic example history and offline dashboard"
    )
    demo.add_argument("directory", type=Path, help="a new directory")
    return cli


def run_review(args) -> int:
    rules = Policy.load(
        args.policy,
        keys=getattr(args, "key", ()),
        ignore=args.ignore,
        mask=args.mask,
        tolerances=args.tolerance,
        strict=args.fail_on_change,
    )
    paths = {
        k: getattr(args, k)
        for k in ("html", "json", "events", "markdown")
        if getattr(args, k, None)
    }
    if args.command == "timeline":
        if not paths:
            raise Problem("timeline requires --html or --json")
        with new_outputs(paths) as pending, connection(args.store) as db:
            data = timeline(History(db), rules, last=args.last, limit=args.limit)
            for name, fn in (("html", render), ("json", json_report)):
                if name in pending:
                    pending[name].write_text(fn(data), encoding="utf-8")
        checks = len(data["reports"])
        failed = sum(bool(r["exceeded"]) for r in data["reports"])
        print(f"{checks} comparisons, {failed} over limits")
        return int(failed > 0)
    source = (
        Files(args.before, args.after)
        if args.command == "diff"
        else Revisions(args.store, args.left, args.right)
    )
    report = review(source, rules, paths, limit=args.limit)
    print(summary(report))
    return int(bool(report["exceeded"]))


def run(args) -> int:
    if args.command in ("diff", "compare", "timeline"):
        return run_review(args)
    if args.command == "desktop":
        try:
            from rowvista.desktop import launch
        except ImportError as exc:
            raise Problem(
                "desktop needs Python with Tk support. The diff command works without it."
            ) from exc
        launch(args.lang)
        return 0
    if args.command == "demo":
        from rowvista.demo import create_demo

        create_demo(args.directory)
        print("Demo ready. Open report.html in the new directory.")
        return 0
    if args.command == "backup":
        revision, versions = backup(args.store, args.out)
        print(f"Verified backup through v{revision} ({versions} stored row versions)")
        return 0
    if args.command == "snapshot":
        if len(args.label) > 120 or not args.label.isprintable():
            raise Problem("label must be printable and at most 120 characters")
        rev, created = snapshot(
            args.store, args.source, args.key, args.label, args.expect, args.allow_empty
        )
        print(f"v{rev} " + ("recorded" if created else "unchanged"))
        return 0
    with connection(args.store) as db:
        history = History(db)
        if args.command == "trace":
            from rowvista.trace import read_key, trace_key

            data = trace_key(history, read_key(args.match, args.match_json), args.mask)
            if args.json:
                with new_outputs({"json": args.json}) as outputs:
                    outputs["json"].write_text(json_report(data), encoding="utf-8")
            print(f"{len(data['events'])} transitions")
            for item in data["events"]:
                print(f"v{item['revision']}  {item['kind']}  {len(item['fields'])} fields")
        if args.command == "history":
            rows = history.revisions()
            if args.json:
                print(json_report(rows), end="")
            else:
                print("VERSION  UTC                  ROWS    WRITTEN   RETIRED  LABEL")
                for r in rows:
                    print(
                        f"{r['id']:>7}  {r['created'][:19]} {r['rows']:>8} {r['written']:>9} {r['retired']:>9}  {r['label']}"
                    )
        if args.command == "restore":
            count = history.restore(history.resolve(args.revision), args.out)
            print(f"Restored {count} rows")
        if args.command == "audit":
            print(f"OK  {history.audit()} stored row versions, {history.latest()} snapshots")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    old_limit = csv.field_size_limit(4 * 1024 * 1024)
    try:
        return run(args)
    except Problem as exc:
        print(f"rowvista: {exc}", file=sys.stderr)
    except (
        UnicodeError,
        json.JSONDecodeError,
        csv.Error,
        EOFError,
        zlib.error,
        KeyError,
        TypeError,
        RecursionError,
        ValueError,
    ):
        print("rowvista: malformed UTF-8 table, policy or history payload", file=sys.stderr)
    except (sqlite3.Error, OSError) as exc:
        print(
            f"rowvista: {type(exc).__name__}, check file format, paths, permissions and locks",
            file=sys.stderr,
        )
    except KeyboardInterrupt:
        print("rowvista: interrupted", file=sys.stderr)
        return 130
    finally:
        csv.field_size_limit(old_limit)
    return 2
