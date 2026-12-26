"""Regenerate the public, synthetic example from the repository root."""

from pathlib import Path
from tempfile import TemporaryDirectory

from rowvista.demo import create_demo


def main():
    with TemporaryDirectory() as folder:
        example = Path(folder) / "example"
        create_demo(example, public=True)
        Path("docs/index.html").write_bytes((example / "report.html").read_bytes())


if __name__ == "__main__":
    main()
