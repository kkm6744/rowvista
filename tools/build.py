"""Create a deterministic Python zip application with no build dependencies."""

import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "rowvista"


def build(out: Path):
    entries = [
        ROOT / "LICENSE",
        *PACKAGE.glob("*.py"),
        *(PACKAGE / "web" / name for name in ("index.html", "app.js", "validate.js", "style.css")),
    ]
    sources = {p.relative_to(ROOT).as_posix(): p for p in entries}
    sources["__main__.py"] = PACKAGE / "__main__.py"
    out.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(out, "x") as archive:
        for name, path in sorted(sources.items()):
            meta = ZipInfo(name)
            meta.create_system = 3
            meta.external_attr = 0o100644 << 16
            archive.writestr(meta, path.read_text(encoding="utf-8").encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, nargs="?", default=Path("dist/rowvista.pyz"))
    build(parser.parse_args().destination)
