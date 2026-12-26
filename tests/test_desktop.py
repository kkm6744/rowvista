import os
import time
import unittest
import weakref

from tests.case import Sandbox


@unittest.skipUnless(os.environ.get("ROWVISTA_GUI_TESTS") == "1", "requires Tk and a display")
class DesktopTests(Sandbox):
    def setUp(self):
        super().setUp()
        import tkinter as tk

        from rowvista.desktop import Desktop

        self.app = Desktop(tk.Tk(), "zh")
        self.addCleanup(self.release_window)
        self.app.set_input(0, self.a)
        self.app.set_input(1, self.b)
        self.app.root.update()

    def release_window(self):
        # A dead Tk interpreter must not survive until another thread runs GC.
        window = weakref.ref(self.app.root)
        self.app.close()
        del self.app
        self.assertIsNone(window())

    def wait(self):
        deadline = time.monotonic() + 10
        while self.app.busy and time.monotonic() < deadline:
            self.app.root.update()
            time.sleep(0.01)
        self.assertFalse(self.app.busy)

    def test_masked_report_matches_cli_bytes(self):
        app = self.app
        app.selectors[0].selection_set(0)
        app.selectors[1].selection_set(1)
        app.samples.set(True)
        app.save(self.html)
        app.close()
        self.assertTrue(app.busy)
        self.wait()
        self.assertEqual(app.result, self.html)
        other = self.root / "cli.html"
        self.review("--mask", "n", "--html", other)
        self.assertEqual(self.html.read_bytes(), other.read_bytes())
        app.save(self.html)
        self.assertFalse(app.busy)

    def test_default_summary_and_input_change_guard(self):
        app = self.app
        app.save(self.html)
        self.assertFalse(app.busy)
        app.selectors[0].selection_set(0)
        app.save(self.html)
        self.wait()
        other = self.root / "cli.html"
        self.review("--limit", 0, "--html", other)
        self.assertEqual(self.html.read_bytes(), other.read_bytes())
        self.write(self.a, "id,n,extra\n1,2,3\n")
        stale = self.root / "stale.html"
        app.save(stale)
        self.wait()
        self.assertFalse(stale.exists())
        self.assertIn("header changed", app.status.get())
        self.assertIsNone(app.result)
