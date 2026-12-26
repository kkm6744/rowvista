import csv
import json
from pathlib import Path
from random import Random

from rowvista.demo import create_demo
from tests.case import Sandbox


class SequenceTests(Sandbox):
    def test_synthetic_demo_and_deterministic_public_view(self):
        dest = self.root / "demo"
        create_demo(dest, public=True)
        data = json.loads(self.read(dest / "report.json"))
        self.assertEqual(len(data["reports"]), 11)
        self.assertEqual(
            data["reports"][-1]["counts"],
            dict(added=31, removed=13, changed=110, same=1157, schema=1),
        )
        self.assertNotIn("Rack ", self.read(dest / "report.html"))
        self.assertEqual(self.read(dest / "report.html"), self.read(Path("docs/index.html")))
        self.cli("demo", dest, code=2)
        self.cli("audit", dest / "plants.rv")
        self.cli(
            "timeline",
            dest / "plants.rv",
            "--last",
            3,
            "--limit",
            150,
            "--policy",
            dest / "rules.json",
            "--json",
            self.out,
            code=1,
        )
        self.assertEqual(self.result()["reports"], data["reports"][-2:])

    def test_bounds_and_single_revision(self):
        self.snap()
        self.cli("compare", self.db, code=2)
        self.cli("timeline", self.db, "--json", self.out, code=2)
        self.snap(source=self.b)
        self.cli("timeline", self.db, code=2)
        for opts in [("--last", 1), ("--last", 32), ("--limit", 1001)]:
            self.cli("timeline", self.db, "--html", self.html, *opts, code=2)
        self.assertFalse(self.html.exists())

    def test_seeded_edits_deletes_and_schema_changes(self):
        """Use independent dictionary equality as the reference for every pair."""
        rng = Random(3827)
        snapshots = []
        inputs = []
        for day in range(20):
            notes = day % 5 in (0, 1)
            columns = ["id", "v", "zone"] + (["note"] if notes else [])
            rng.shuffle(columns)
            rows = {}
            for i in range(77):
                if rng.random() < 0.22:
                    continue
                row = {"id": str(i // 3), "zone": str(i % 3), "v": str(rng.randrange(5))}
                if notes:
                    row["note"] = rng.choice(["", "foo", "a,b", "a\nb", "雪"])
                rows[(row["id"], row["zone"])] = row
            src = self.root / f"day{day}.csv"
            with src.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, columns)
                writer.writeheader()
                values = list(rows.values())
                rng.shuffle(values)
                writer.writerows(values)
            self.cli("snapshot", self.db, src, "--key", "id", "--key", "zone", "--expect", day)
            inputs.append(src)
            snapshots.append((set(columns), rows))
        self.cli("audit", self.db)
        self.cli("timeline", self.db, "--last", 20, "--json", self.out)
        series = self.result()["reports"]
        self.assertEqual(len(series), 19)
        for i in range(20):
            restored = self.root / f"{i}.csv"
            self.cli("restore", self.db, i + 1, "--out", restored)
            with restored.open(encoding="utf-8", newline="") as stream:
                actual = {(r["id"], r["zone"]): r for r in csv.DictReader(stream)}
            self.assertEqual(actual, snapshots[i][1])
        for a, b in [(i, i + 1) for i in range(19)] + [(0, 11), (16, 3), (5, 5)]:
            cols1, left = snapshots[a]
            cols2, right = snapshots[b]
            common = left.keys() & right.keys()
            edits = {k for k in common if any(left[k][c] != right[k][c] for c in cols1 & cols2)}
            expected = dict(
                added=len(right.keys() - left.keys()),
                removed=len(left.keys() - right.keys()),
                same=len(common - edits),
                changed=len(edits),
                schema=len(cols1 ^ cols2),
            )
            self.out.unlink()
            self.cli("compare", self.db, a + 1, b + 1, "--json", self.out)
            data = self.result()
            self.assertEqual(data["counts"], expected)
            if b == a + 1:
                self.assertEqual(series[a], {**data, "versions": []})
            self.out.unlink()
            self.cli(
                "diff", inputs[a], inputs[b], "--key", "id", "--key", "zone", "--json", self.out
            )
            self.assertEqual(self.result(), {**data, "versions": [], "range": []})
