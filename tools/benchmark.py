"""Generate two independent, reverse-ordered inputs in a new temporary directory."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

KEYS = ["--key", "site", "--key", "key"]


def run(*args):
    started = perf_counter()
    process = subprocess.run(
        [sys.executable, "-m", "rowvista", *map(str, args)], capture_output=True, text=True
    )
    if process.returncode:
        raise RuntimeError(process.stderr or process.stdout)
    print(f"{args[0]:10} {perf_counter() - started:6.2f}s  {process.stdout.strip()}", flush=True)


def generate(path, n, *, second):
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write("site,key,qty,status\n")
        for i in range(n + 10, 10, -1) if second else range(n):
            value = i % 31 + int(second and i % 100 == 0)
            stream.write(f"{i % 4},{i // 4},{value},good\n")


def benchmark(folder, n):
    a, b, db = folder / "a.csv", folder / "b.csv", folder / "history.rv"
    direct, stored = folder / "direct.json", folder / "stored.json"
    generate(a, n, second=False)
    generate(b, n, second=True)
    run("diff", a, b, *KEYS, "--json", direct)
    run("snapshot", db, a, *KEYS)
    run("snapshot", db, b)
    run("compare", db, "--json", stored)
    run("audit", db)
    report = json.loads(direct.read_text(encoding="utf-8"))
    history = json.loads(stored.read_text(encoding="utf-8"))
    edits = (n - 1) // 100
    expected = {"added": 11, "removed": 11, "changed": edits, "schema": 0, "same": n - 11 - edits}
    if report["counts"] != expected or report != {**history, "versions": [], "range": []}:
        raise RuntimeError("comparison mismatch")
    for version, source in enumerate((a, b), 1):
        restored = folder / f"{version}.tsv.gz"
        run("restore", db, version, "--out", restored)
        run("diff", restored, source, *KEYS, "--fail-on-change")
    print(f"Verified two {n:,}-row files. History size {db.stat().st_size:,} bytes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=150000)
    args = parser.parse_args()
    if args.rows < 100:
        parser.error("choose at least 100 rows")
    with TemporaryDirectory() as temp:
        benchmark(Path(temp), args.rows)
