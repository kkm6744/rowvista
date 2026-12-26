"""Exercise the CLI in fresh directories. Never use user data as fixtures."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rowvista.cli import main


class Sandbox(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "ledger with spaces.rv"
        self.a = self.root / "before.csv"
        self.b = self.root / "after.csv"
        self.out = self.root / "result.json"
        self.html = self.root / "result.html"
        self.rules = self.root / "rules.json"
        self.events = self.root / "events.jsonl"
        self.a.write_text("id,n\n1,10\n2,20\n", encoding="utf-8")
        self.b.write_text("id,n\n2,30\n3,40\n", encoding="utf-8")

    def write(self, path, text):
        path.write_text(text, encoding="utf-8", newline="")

    def read(self, path):
        return path.read_text(encoding="utf-8")

    def result(self):
        return json.loads(self.read(self.out))

    def cli(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main([str(arg) for arg in args])
        self.assertEqual(status, code, str(args) + "\n" + out.getvalue() + err.getvalue())
        if code in (0, 1):
            self.assertEqual(err.getvalue(), "")
        return out.getvalue() + err.getvalue()

    def snap(self, *extra, source=None, code=0):
        return self.cli("snapshot", self.db, source or self.a, "--key", "id", *extra, code=code)

    def review(self, *extra, code=0):
        return self.cli("diff", self.a, self.b, "--key", "id", *extra, code=code)
