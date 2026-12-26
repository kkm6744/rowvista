"""Reproducible synthetic stock ledger. No downloaded sample data."""

from __future__ import annotations

import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from rowvista.files import Problem, new_outputs
from rowvista.policy import Policy
from rowvista.report import json_report, render
from rowvista.store import History, connection, snapshot
from rowvista.timeline import timeline

KEYS = ["site", "lot"]
POLICY = {
    "key": KEYS,
    "ignore": ["counted"],
    "mask": ["bin"],
    "tolerance": {"price": "0.05"},
    "max": {"added": 40, "removed": 8, "changed": 100, "schema": 0},
}
SIZES = [1100, 1120, 1124, 1190, 1170, 1177, 1225, 1230, 1212, 1268, 1280, 1298]
PLANTS = [
    "Fern",
    "Anemone",
    "Aster",
    "Dahlia",
    "Hoya",
    "Buttercup",
    "Tulip",
    "Heather",
    "Iris",
    "Palm",
    "Bluebell",
    "Sage",
    "Succulent",
    "Peony",
    "Cactus",
    "Lily",
]


def generate(path: Path, day: int) -> None:
    header = ["site", "lot", "plant", "stock", "price", "status", "bin", "counted"]
    if day == 12:
        header.append("grade")
    start = 13 if day == 12 else 0
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for i in range(start, SIZES[day - 1] + start):
            price = 350 + (i * 123) % 1900
            stock = 5 + (i * 41) % 175
            status = "Ready"
            counted = 1
            for j in range(2, day + 1):
                if (i + j * 7) % 25 == 0:
                    stock += 9 + j
                    counted = j
                if (i + j * 2) % 37 == 0:
                    price += 125
                if (i + j * 3) % 47 == 0:
                    status = "Hold"
                if (i + j * 5) % 69 == 0:
                    price += 2
            row = [
                ["East", "North", "South", "West"][i % 4],
                f"P-{i // 4 + 1000}",
                PLANTS[i % 16],
                str(stock),
                f"{price // 100}.{price % 100:02}",
                status,
                f"Rack {i % 99}",
                str(counted),
            ]
            if day == 12:
                row.append("B" if i % 5 == 0 else "A")
            writer.writerow(row)


def create_demo(path: Path, *, public=False) -> None:
    if path.exists():
        raise Problem("use a new demo directory")
    target = path
    with TemporaryDirectory(dir=target.parent) as directory:
        path = Path(directory)
        store = path / "plants.rv"
        policy = path / "rules.json"
        policy.write_text(json_report(POLICY), encoding="utf-8")
        for day in range(1, 13):
            name = "after.csv" if day == 12 else "before.csv" if day == 11 else "stage.csv"
            source = path / name
            generate(source, day)
            snapshot(store, source, KEYS, f"May {day:02}", day - 1, False)
        (path / "stage.csv").unlink()
        with connection(store) as db:
            history = History(db)
            report = timeline(history, Policy.load(policy), limit=150)
            if public:
                for item in report["versions"]:
                    item["created"] = f"2026-05-{item['id']:02}T12:00:00+00:00"
        target.mkdir(mode=0o700)
        try:
            names = [
                "before.csv",
                "after.csv",
                "plants.rv",
                "rules.json",
                "report.json",
                "report.html",
            ]
            with new_outputs({n: target / n for n in names}) as pending:
                for name in names[:4]:
                    pending[name].write_bytes((path / name).read_bytes())
                pending["report.json"].write_text(json_report(report), encoding="utf-8")
                pending["report.html"].write_text(
                    render(report, demo=public), encoding="utf-8", newline="\n"
                )
        except BaseException:
            if not any(target.iterdir()):
                target.rmdir()
            raise
