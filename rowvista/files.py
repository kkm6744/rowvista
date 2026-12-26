"""Snapshot file formats and publication of new outputs."""

from __future__ import annotations

import csv
import gzip
import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


class Problem(Exception):
    """Expected input or state error, safe to describe without printing cell values."""


@dataclass(frozen=True)
class Table:
    columns: list[str]
    count: int


def pack(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def check_names(names: list[str], what: str) -> None:
    if not isinstance(names, list) or any(
        not isinstance(s, str) or not s.strip() or "\x00" in s for s in names
    ):
        raise Problem(f"{what} must contain nonblank names")
    if len(names) != len(set(names)):
        raise Problem(f"duplicate name in {what}")


def delimiter(path: Path) -> str:
    suffix = Path(path.name.lower().removesuffix(".gz")).suffix
    if suffix not in (".csv", ".tsv"):
        raise Problem("expected .csv, .tsv, .csv.gz or .tsv.gz")
    return "\t" if suffix == ".tsv" else ","


@contextmanager
def csv_file(path: Path, mode: str, *, target: Path | None = None):
    name = target or path
    opener = gzip.open if name.name.lower().endswith(".gz") else open
    encoding = "utf-8-sig" if mode == "rt" else "utf-8"
    with opener(path, mode, newline="", encoding=encoding) as stream:
        yield stream


def header(rows, name: str) -> list[str]:
    columns = next(rows, None)
    if not columns:
        raise Problem(f"{name} has no header")
    check_names(columns, "header")
    return columns


def read_header(path: Path) -> list[str]:
    sep = delimiter(path)
    with csv_file(path, "rt") as stream:
        return header(csv.reader(stream, delimiter=sep, strict=True), "input")


def stage(db: sqlite3.Connection, table: str, path: Path, keys: list[str]) -> Table:
    """Stream rows to an indexed scratch table. Values never appear in validation errors."""
    if table not in ("incoming", "baseline"):
        raise ValueError("invalid scratch table")
    check_names(keys, "key")
    if not keys:
        raise Problem("choose at least one key column with --key")
    db.execute(f"DROP TABLE IF EXISTS temp.{table}")
    db.execute(f"CREATE TEMP TABLE {table}(k TEXT PRIMARY KEY, v TEXT, pos INTEGER) WITHOUT ROWID")
    sep = delimiter(path)
    with csv_file(path, "rt") as stream:
        rows = csv.reader(stream, delimiter=sep, strict=True)
        columns = header(rows, table)
        if set(keys) - set(columns):
            raise Problem(f"{table} is missing a key column")
        indices = [columns.index(k) for k in keys]
        count = 0
        cursor = db.cursor()
        for count, row in enumerate(rows, 1):
            record = count + 1
            if len(row) != len(columns):
                raise Problem(
                    f"{table} record {record} has {len(row)} fields, expected {len(columns)}"
                )
            key = [row[i] for i in indices]
            if not all(k.strip() for k in key):
                raise Problem(f"{table} record {record} has a blank key")
            encoded = pack(key)
            payload = pack(dict(zip(columns, row, strict=True)))
            try:
                cursor.execute(f"INSERT INTO {table} VALUES(?,?,?)", (encoded, payload, record))
            except sqlite3.IntegrityError as exc:
                first = db.execute(f"SELECT pos FROM {table} WHERE k=?", (encoded,)).fetchone()[0]
                raise Problem(f"{table} duplicate key at records {first} and {record}") from exc
    return Table(columns, count)


@contextmanager
def new_outputs(paths: dict[str, Path]):
    """Build files off to the side. Hard links fail atomically if a target appears."""
    pending: dict[str, Path] = {}
    published: list[str] = []
    if len({p.resolve() for p in paths.values()}) != len(paths):
        raise Problem("output paths must be different")
    try:
        for key, path in paths.items():
            if path.exists() or path.is_symlink():
                raise Problem(f"{key} output already exists, choose a new path")
            fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".rowvista-")
            os.close(fd)
            pending[key] = Path(temp)
        yield pending
        for key, path in paths.items():
            os.link(pending[key], path)
            published.append(key)
    except BaseException:
        for key in published:
            if paths[key].exists() and paths[key].samefile(pending[key]):
                paths[key].unlink()
        raise
    finally:
        for temp_path in pending.values():
            temp_path.unlink(missing_ok=True)
