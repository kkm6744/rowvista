import csv
import gzip
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from unittest.mock import patch

from rowvista.files import new_outputs
from rowvista.store import History, connection
from tests.case import Sandbox


class HistoryTests(Sandbox):
    def versions(self):
        return json.loads(self.cli("history", self.db, "--json"))

    def test_incremental_storage_and_no_op(self):
        self.snap("--expect", 0, "--label", "α一")
        self.write(self.a, "n,id\n20,2\n10,1\n")
        self.assertIn("unchanged", self.snap("--label", "ignored"))
        self.write(self.a, "n,id\n21,2\n10,1\n")
        self.cli("snapshot", self.db, self.a)
        a, b = self.versions()
        self.assertEqual(a["label"], "α一")
        self.assertEqual((b["written"], b["retired"]), (1, 1))
        self.assertIn("3 stored", self.cli("audit", self.db))
        self.cli("compare", self.db, "latest", 1, "--json", self.out)
        self.assertEqual(
            self.result()["events"][0]["fields"], [dict(name="n", before="21", after="20")]
        )

    def test_empty_with_header_only_is_explicit(self):
        self.write(self.a, "id,n\n")
        self.snap(code=2)
        self.assertFalse(self.db.exists())
        self.snap("--allow-empty")
        self.write(self.a, "id,m\n")
        self.snap("--allow-empty")
        self.cli("compare", self.db, "--json", self.out)
        self.assertEqual(self.result()["counts"]["schema"], 2)
        self.cli("audit", self.db)

    def test_duplicate_wrong_key_stale_write_do_not_damage_history(self):
        self.snap()
        original = self.db.read_bytes()
        self.write(self.b, "id,n\nprivate,3\nprivate,5\n")
        error = self.snap(source=self.b, code=2)
        self.assertIn("records 2 and 3", error)
        self.assertNotIn("private", error)
        self.cli("snapshot", self.db, self.a, "--key", "n", code=2)
        self.snap("--expect", 0, code=2)
        self.assertEqual(self.db.read_bytes(), original)
        self.assertEqual(len(self.versions()), 1)
        self.cli("audit", self.db)

    def test_first_snapshot_duplicate_never_published(self):
        self.write(self.a, "id,n\n1,1\n1,2\n")
        self.snap(code=2)
        self.assertFalse(self.db.exists())
        self.assertFalse(list(self.root.glob(".rowvista-*")))

    def test_interrupted_transaction_rolls_back_retirements(self):
        self.snap()
        with self.assertRaises(KeyboardInterrupt), connection(self.db, write=True) as db:
            History(db).append(self.b, ["id"], "", 1, False)
            self.assertEqual(History(db).latest(), 2)
            raise KeyboardInterrupt
        self.assertEqual(len(self.versions()), 1)
        self.cli("audit", self.db)
        self.snap("--expect", 1, source=self.b)

    def test_concurrent_expected_revision_has_one_winner(self):
        self.snap()
        c = self.root / "other.csv"
        self.write(c, "id,n\n3,55\n")
        procs = [
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "rowvista",
                    "snapshot",
                    str(self.db),
                    str(p),
                    "--expect",
                    "1",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for p in (self.b, c)
        ]
        try:
            messages = [p.communicate(timeout=20) for p in procs]
        finally:
            for p in procs:
                if p.poll() is None:
                    p.kill()
                    p.communicate()
        self.assertEqual(sorted(p.returncode for p in procs), [0, 2], messages)
        self.assertIn("expected revision 1, found 2", "".join(m[1] for m in messages))
        self.assertEqual(len(self.versions()), 2)
        self.cli("audit", self.db)

    def test_restore_preserves_strings_and_refuses_existing_outputs(self):
        self.write(self.a, 'n,id\n"line\n2",002\n=1+1,001\n')
        self.snap()
        self.snap(source=self.b)
        target = self.root / "restored.tsv.gz"
        self.cli("restore", self.db, "prev", "--out", target)
        with gzip.open(target, "rt", encoding="utf-8", newline="") as f:
            self.assertEqual(
                list(csv.reader(f, delimiter="\t")),
                [["n", "id"], ["=1+1", "001"], ["line\n2", "002"]],
            )
        contents = target.read_bytes()
        self.cli("restore", self.db, 2, "--out", target, code=2)
        self.assertEqual(target.read_bytes(), contents)
        self.cli("restore", self.db, 99, "--out", self.a, code=2)
        self.cli("diff", target, self.a, "--key", "id", "--fail-on-change")

    def test_trace_distinguishes_rebirth_and_replacement(self):
        self.snap()
        for body in ["1,11", "2,20", "1,11", "2,21"]:
            self.write(self.a, "id,n\n" + body + "\n")
            self.snap()
        self.cli("trace", self.db, "--match", "id", "1", "--mask", "n", "--json", self.out)
        self.assertEqual(
            [(v["revision"], v["kind"]) for v in self.result()["events"]],
            [(1, "added"), (2, "changed"), (3, "removed"), (4, "added"), (5, "removed")],
        )
        self.assertNotIn('"11"', self.read(self.out))
        self.cli("trace", self.db, "--match", "id", "missing", code=2)
        self.cli("trace", self.db, "--match", "id", "1", "--match", "id", "1", code=2)
        self.cli("trace", self.db, "--match", "id", "1", "--mask", "unknown", code=2)
        self.write(self.rules, '{"id":"1"}')
        self.assertIn("5 transitions", self.cli("trace", self.db, "--match-json", self.rules))
        self.cli("audit", self.db)

    def test_audit_rejects_counter_corruption(self):
        self.snap()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("UPDATE revisions SET n=42")
            db.commit()
        self.cli("audit", self.db, code=2)
        target = self.root / "out.csv"
        self.cli("restore", self.db, 1, "--out", target, code=2)
        self.assertFalse(target.exists())

    def test_wrong_database_and_future_format_are_untouched(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TABLE something(x)")
        original = self.db.read_bytes()
        self.snap(code=2)
        self.assertEqual(self.db.read_bytes(), original)
        self.db.unlink()
        self.snap()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("PRAGMA user_version=999")
        self.assertIn("unsupported", self.snap(code=2))

    def test_output_race_does_not_replace_competing_file(self):
        with (
            self.assertRaises(FileExistsError),
            new_outputs({"a": self.out, "b": self.html}) as files,
        ):
            self.write(files["a"], "one")
            self.write(files["b"], "two")
            self.write(self.html, "theirs")
        self.assertEqual(self.read(self.html), "theirs")
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob(".rowvista-*")))

    def test_partial_io_failure_does_not_leave_reports(self):
        real_link = os.link

        def link(first, second):
            if second == self.out:
                raise OSError("simulated I/O failure")
            return real_link(first, second)

        with patch("rowvista.files.os.link", side_effect=link):
            self.review("--json", self.out, "--html", self.html, code=2)
        self.assertFalse(self.html.exists())
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob(".rowvista-*")))

    def test_policy_and_history_keys_must_match(self):
        self.snap()
        self.snap(source=self.b)
        self.write(self.rules, '{"key":["n"]}')
        for command in ["compare", "timeline"]:
            self.cli(command, self.db, "--policy", self.rules, "--json", self.out, code=2)
            self.assertFalse(self.out.exists())
