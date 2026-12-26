"""Package the standalone application with synthetic examples and both guides."""

from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools.build import ROOT

CONTENTS = [
    "dist/rowvista.pyz",
    "README.md",
    "README.zh-CN.md",
    "LICENSE",
    "ROADMAP.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "examples/before.csv",
    "examples/after.csv",
    "examples/rules.json",
    "media/review.png",
    "media/desktop-zh.png",
    "docs/guide.md",
    "docs/storage.md",
    "docs/benchmark.md",
    "docs/index.html",
]


def main():
    with ZipFile(ROOT / "dist" / "RowVista-starter.zip", "x") as archive:
        for name in CONTENTS:
            path = ROOT / name
            target = name.removeprefix("dist/")
            entry = ZipInfo("RowVista/" + target)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    main()
