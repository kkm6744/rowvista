"""Exercise the published history separately from the source."""

import os
import sqlite3
from contextlib import closing
from unittest.mock import patch

from rowvista.store import History, backup, connection
from tests.case import Sandbox


class BackupTests(Sandbox):
    def setUp(self):
        super().setUp()
        self.snap()
        self.copy = self.root / "portable 演示.rv"

    def verify(self, *tables):
        self.cli("audit", self.copy)
        for rev, table in enumerate(tables, start=1):
            output = self.root / f"restore-{rev}.csv"
            self.cli("restore", self.copy, rev, "--out", output)
            self.assertEqual(self.read(output), self.read(table))

    def test_copy_with_uncommitted_writer_and_reader(self):
        with connection(self.db, write=True) as writer, connection(self.db) as reader:
            History(writer).append(self.b, ["id"], "pending", 1, False)
            self.assertIn("through v1", self.cli("backup", self.db, "--out", self.copy))
            self.assertEqual(History(reader).latest(), 1)
        self.assertIn("2 snapshots", self.cli("audit", self.db))
        self.assertIn("1 snapshots", self.cli("audit", self.copy))
        self.verify(self.a)

    def test_wal_copy_survives_source_removal(self):
        with closing(sqlite3.connect(self.db)) as live:
            live.execute("PRAGMA journal_mode=WAL").fetchone()
            live.execute("BEGIN")
            live.execute("SELECT count(*) FROM revisions").fetchone()
            self.snap(source=self.b)
            self.assertTrue(self.db.with_name(self.db.name + "-wal").exists())
            self.assertEqual(backup(self.db, self.copy), (2, 4))
        self.db.unlink()
        self.verify(self.a, self.b)
        self.assertFalse(list(self.root.glob(".rowvista-*")))
        self.assertFalse(list(self.root.glob(self.copy.name + "-*")))

    def test_invalid_or_existing_destination(self):
        original = self.db.read_bytes()
        for path in [
            self.a,
            self.db,
            self.root,
            self.root / "missing" / "copy.rv",
            self.root / "history.rv-wal",
        ]:
            self.cli("backup", self.db, "--out", path, code=2)
        sidecar = self.copy.with_name(self.copy.name + "-wal")
        self.write(sidecar, "other data")
        self.cli("backup", self.db, "--out", self.copy, code=2)
        self.assertEqual(self.read(sidecar), "other data")
        self.assertFalse(self.copy.exists())
        self.assertEqual(self.db.read_bytes(), original)
        self.assertEqual(self.read(self.a), "id,n\n1,10\n2,20\n")

    def test_path_created_at_publication(self):
        link = os.link

        def race(src, dst):
            self.write(dst, "someone else's work")
            link(src, dst)

        with patch("rowvista.files.os.link", side_effect=race):
            self.cli("backup", self.db, "--out", self.copy, code=2)
        self.assertEqual(self.read(self.copy), "someone else's work")
        self.assertFalse(list(self.root.glob(".rowvista-*")))
        self.cli("audit", self.db)

    def check_failed_copy(self, factory, failure):
        original = self.db.read_bytes()
        connect = sqlite3.connect
        with patch(
            "rowvista.store.sqlite3.connect",
            side_effect=lambda *a, **k: connect(*a, **k, factory=factory),
        ):
            with self.assertRaises(failure) as caught:
                backup(self.db, self.copy)
        self.assertFalse(self.copy.exists())
        self.assertFalse(list(self.root.glob(".rowvista-*")))
        self.assertEqual(self.db.read_bytes(), original)
        self.cli("audit", self.db)
        return caught.exception

    def test_sqlite_full_during_copy(self):
        class Limited(sqlite3.Connection):
            def backup(self, target, **kwargs):
                target.execute("PRAGMA max_page_count=2").fetchone()
                super().backup(target, **kwargs)

        error = self.check_failed_copy(Limited, sqlite3.Error)
        self.assertIn("full", str(error).lower())

    def test_interrupt_during_copy(self):
        def stop(status, remaining, total):
            raise KeyboardInterrupt

        class Interrupted(sqlite3.Connection):
            def backup(self, target, **kwargs):
                super().backup(target, pages=1, progress=stop)

        self.check_failed_copy(Interrupted, KeyboardInterrupt)

    def test_corrupt_history_is_not_published(self):
        with connection(self.db, write=True) as db:
            db.execute("UPDATE revisions SET n=99")
        self.assertIn("incorrect counters", self.cli("backup", self.db, "--out", self.copy, code=2))
        self.assertFalse(self.copy.exists())
        self.assertFalse(list(self.root.glob(".rowvista-*")))
