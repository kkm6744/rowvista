"""A single dataset with immutable revisions and half-open row lifetimes."""

from __future__ import annotations

import csv
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from rowvista.files import (
    Problem,
    Table,
    check_names,
    csv_file,
    delimiter,
    new_outputs,
    pack,
    stage,
)

APP_ID = 0x52565354
SCHEMA_VERSION = 1
DDL = """
CREATE TABLE identity(keys_json TEXT NOT NULL);
CREATE TABLE revisions(
    id INTEGER PRIMARY KEY, label TEXT NOT NULL, created TEXT NOT NULL,
    header TEXT NOT NULL, n INTEGER NOT NULL, written INTEGER NOT NULL,
    retired INTEGER NOT NULL
);
CREATE TABLE spans(
    k TEXT NOT NULL, v TEXT NOT NULL, born INTEGER NOT NULL REFERENCES revisions(id),
    gone INTEGER REFERENCES revisions(id), CHECK (gone IS NULL OR gone > born),
    PRIMARY KEY(k,born)
) WITHOUT ROWID;
CREATE UNIQUE INDEX active ON spans(k) WHERE gone IS NULL;
CREATE INDEX from_version ON spans(born);
CREATE INDEX to_version ON spans(gone) WHERE gone IS NOT NULL;
"""
ACTIVE = "born <= ? AND (gone IS NULL OR gone > ?)"


@contextmanager
def connection(path: Path | None, *, write=False, create=False):
    if path is None:
        url = ""
    else:
        url = path.absolute().as_uri() + ("?mode=rw" if write else "?mode=ro")
    db = sqlite3.connect(url, uri=True, timeout=5, isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA temp_store=FILE")
        db.execute("PRAGMA cache_size=-8192")
        if create:
            db.executescript(DDL)
            db.execute(f"PRAGMA application_id={APP_ID}")
            db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if path is not None:
            if db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
                raise Problem("not a RowVista history file")
            if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                raise Problem("unsupported history format, leave the original file intact")
        yield db
        db.commit()
    finally:
        db.close()


class History:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def keys(self) -> list[str]:
        entry = self.db.execute("SELECT keys_json FROM identity").fetchone()
        if not entry:
            raise Problem("history has no identity")
        keys = json.loads(entry[0])
        check_names(keys, "stored key")
        if not keys:
            raise Problem("history has empty identity")
        return keys

    def latest(self) -> int:
        return self.db.execute("SELECT coalesce(max(id),0) FROM revisions").fetchone()[0]

    def revisions(self) -> list[dict]:
        result = self.db.execute(
            "SELECT id,label,created,n,written,retired FROM revisions ORDER BY id"
        )
        names = ["id", "label", "created", "rows", "written", "retired"]
        return [dict(zip(names, row, strict=True)) for row in result]

    def resolve(self, value: str) -> int:
        last = self.latest()
        options = {"latest": last, "prev": last - 1}
        if value in options:
            n = options[value]
        elif value.isascii() and value.isdigit() and len(value) < 16:
            n = int(value)
        else:
            raise Problem("use a revision number, prev or latest")
        if not 1 <= n <= last:
            raise Problem(f"revision unavailable in history with {last} snapshots")
        return n

    def info(self, rev: int) -> Table:
        data = self.db.execute("SELECT header,n FROM revisions WHERE id=?", (rev,)).fetchone()
        if not data:
            raise Problem(f"missing revision {rev}")
        columns = json.loads(data[0])
        check_names(columns, "stored header")
        if not columns or type(data[1]) is not int or data[1] < 0:
            raise Problem("invalid revision metadata")
        return Table(columns, data[1])

    def transitions(self, identity: dict[str, str]):
        """Yield a single key's inserts, replacements and deletes in revision order."""
        keys = self.keys()
        if (
            not isinstance(identity, dict)
            or set(keys) != set(identity)
            or not all(isinstance(v, str) and v.strip() for v in identity.values())
        ):
            raise Problem("provide exactly one nonblank string for each key column")
        target = pack([identity[k] for k in keys])
        previous, end = None, None
        for born, gone, payload in self.db.execute(
            "SELECT born,gone,v FROM spans WHERE k=? ORDER BY born", (target,)
        ):
            if previous is not None:
                if not end or end > born:
                    raise Problem("overlapping versions for one key")
                if end < born:
                    yield end, previous, None
                    previous = None
            data = json.loads(payload)
            if (
                not isinstance(data, dict)
                or not all(isinstance(v, str) for v in data.values())
                or any(data.get(k) != v for k, v in identity.items())
            ):
                raise Problem("invalid history row")
            yield born, previous, data
            previous, end = data, gone
        if end:
            yield end, previous, None

    def boundary(self, rev: int) -> sqlite3.Cursor:
        """Only a replacement has both a retirement and a birth at the same revision."""
        return self.db.execute(
            """
            SELECT a.k, a.v, b.v FROM spans a
            LEFT JOIN spans b ON b.k=a.k AND b.born=?1 WHERE a.gone=?1
            UNION ALL
            SELECT b.k, NULL, b.v FROM spans b WHERE b.born=?1 AND NOT EXISTS
            (SELECT 1 FROM spans a WHERE a.k=b.k AND a.gone=?1)
            ORDER BY 1
        """,
            (rev,),
        )

    def append(
        self, path: Path, keys: list[str], label: str, expected: int | None, allow_empty: bool
    ):
        last = self.latest()
        if expected is not None and expected != last:
            raise Problem(f"expected revision {expected}, found {last}")
        if last:
            stored = self.keys()
            if keys and stored != keys:
                raise Problem("key definition differs from this history")
            keys = stored
        else:
            self.db.execute("INSERT INTO identity VALUES(?)", (pack(keys),))
        table = stage(self.db, "incoming", path, keys)
        if not table.count and not allow_empty:
            raise Problem("no data records, use --allow-empty to record an empty table")
        rev = last + 1
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.db.execute(
            "INSERT INTO revisions VALUES (?,?,?,?,?,0,0)",
            (rev, label, stamp, pack(table.columns), table.count),
        )
        retired = self.db.execute(
            """
            UPDATE spans SET gone=? WHERE gone IS NULL AND NOT EXISTS
            (SELECT 1 FROM incoming i WHERE i.k=spans.k AND i.v=spans.v)
        """,
            (rev,),
        ).rowcount
        written = self.db.execute(
            """
            INSERT INTO spans(k,v,born) SELECT k,v,? FROM incoming i
            WHERE NOT EXISTS (SELECT 1 FROM spans s WHERE s.gone IS NULL AND s.k=i.k)
        """,
            (rev,),
        ).rowcount
        if last and not (retired or written) and set(table.columns) == set(self.info(last).columns):
            self.db.execute("DELETE FROM revisions WHERE id=?", (rev,))
            return last, False
        self.db.execute(
            "UPDATE revisions SET written=?,retired=? WHERE id=?", (written, retired, rev)
        )
        return rev, True

    def materialize(self, rev: int, table: str) -> Table:
        if table not in ("incoming", "baseline"):
            raise ValueError("unknown scratch table")
        info = self.info(rev)
        self.db.execute(f"DROP TABLE IF EXISTS temp.{table}")
        self.db.execute(f"CREATE TEMP TABLE {table}(k TEXT PRIMARY KEY, v TEXT) WITHOUT ROWID")
        count = self.db.execute(
            f"INSERT INTO {table} SELECT k,v FROM spans WHERE {ACTIVE}", (rev, rev)
        ).rowcount
        if count != info.count:
            raise Problem(f"invalid row count in revision {rev}")
        return info

    def restore(self, rev: int, path: Path) -> int:
        info = self.info(rev)
        sep = delimiter(path)
        keys = self.keys()
        if not set(keys) <= set(info.columns):
            raise Problem("missing stored keys")
        with new_outputs({"table": path}) as outputs:
            with csv_file(outputs["table"], "wt", target=path) as stream:
                writer = csv.writer(stream, delimiter=sep)
                writer.writerow(info.columns)
                count = 0
                rows = self.db.execute(
                    f"SELECT k,v FROM spans WHERE {ACTIVE} ORDER BY k", (rev, rev)
                )
                for key, payload in rows:
                    data = json.loads(payload)
                    if (
                        not isinstance(data, dict)
                        or set(data) != set(info.columns)
                        or not all(isinstance(v, str) for v in data.values())
                        or pack([data[k] for k in keys]) != key
                    ):
                        raise Problem("invalid row payload during restore")
                    writer.writerow([data[col] for col in info.columns])
                    count += 1
                if count != info.count:
                    raise Problem("inconsistent history row count")
        return count

    def audit(self) -> int:
        if self.db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise Problem("SQLite integrity check failed")
        if self.db.execute("PRAGMA foreign_key_check").fetchone():
            raise Problem("broken revision reference")
        keys = self.keys()
        history = self.revisions()
        if not history or self.db.execute("SELECT count(*) FROM identity").fetchone()[0] != 1:
            raise Problem("invalid history metadata")
        headers = [set(self.info(i + 1).columns) for i in range(len(history))]
        schema_epoch = [1]
        for i, header in enumerate(headers):
            if not set(keys) <= header:
                raise Problem("stored header missing key")
            if i:
                schema_epoch.append(schema_epoch[-1] + int(header != headers[i - 1]))
        added, retired = [0] * len(history), [0] * len(history)
        previous, end, total = None, 0, 0
        for key, payload, born, gone in self.db.execute(
            "SELECT k,v,born,gone FROM spans ORDER BY k,born"
        ):
            if (
                type(born) is not int
                or not 1 <= born <= len(history)
                or gone is not None
                and (type(gone) is not int or not born < gone <= len(history))
            ):
                raise Problem("invalid row interval")
            if schema_epoch[born - 1] != schema_epoch[(gone or len(history) + 1) - 2]:
                raise Problem("row crosses inconsistent schemas")
            if key == previous and born < end:
                raise Problem("overlapping versions for one key")
            data = json.loads(payload)
            if (
                not isinstance(data, dict)
                or set(data) != headers[born - 1]
                or not all(isinstance(v, str) for v in data.values())
            ):
                raise Problem("invalid row payload")
            if not all(data[k].strip() for k in keys) or pack([data[k] for k in keys]) != key:
                raise Problem("row key mismatch")
            added[born - 1] += 1
            if gone is not None:
                retired[gone - 1] += 1
            previous, end = key, gone or len(history) + 1
            total += 1
        current = 0
        for i, item in enumerate(history):
            current += added[i] - retired[i]
            if (
                current != item["rows"]
                or added[i] != item["written"]
                or retired[i] != item["retired"]
            ):
                raise Problem(f"incorrect counters in revision {i + 1}")
        return total


def backup(store: Path, path: Path) -> tuple[int, int]:
    """Copy a pinned committed revision, then audit without holding the source lock."""
    suffixes = ("-journal", "-wal", "-shm")
    if path.name.lower().endswith(suffixes):
        raise Problem("choose a backup name that is not a SQLite sidecar")
    with new_outputs({"backup": path}) as outputs:
        pending = outputs["backup"]
        with connection(store) as source, closing(sqlite3.connect(pending)) as target:
            source.backup(target, pages=128)
            # A WAL source must still yield a self-contained, single-file copy.
            if target.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
                raise Problem("could not finalize backup")
        with connection(pending) as db:
            history = History(db)
            versions = history.audit()
            revision = history.latest()
        for suffix in suffixes:
            sidecar = path.with_name(path.name + suffix)
            if sidecar.exists() or sidecar.is_symlink():
                raise Problem("backup destination has SQLite sidecars, choose a new name")
    return revision, versions


def snapshot(
    store: Path, path: Path, keys: list[str], label: str, expected: int | None, allow_empty: bool
):
    if store.is_symlink():
        raise Problem("use a regular history file for writing")
    if store.exists():
        with connection(store, write=True) as db:
            return History(db).append(path, keys, label, expected, allow_empty)
    with new_outputs({"history": store}) as outputs:
        with connection(outputs["history"], write=True, create=True) as db:
            return History(db).append(path, keys, label, expected, allow_empty)
