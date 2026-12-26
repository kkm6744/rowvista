# Contributing to RowVista

Start with a small invented dataset and a clear user-visible result. Keep the core runnable with the Python standard library. UI code calls the same review service as the CLI.

## Development

Use a fresh checkout with Python 3.10 or newer. Run commands at the repository root. The basic suite has no third-party dependencies.

```sh
python3 -m unittest discover -s tests -v
python3 -m tools.benchmark --rows 1000
python3 -m tools.publish_demo
git diff --exit-code docs/index.html
```

The suite checks the committed demo. After editing the report, regenerate the demo before running tests. The two optional Tk tests require a display. On Linux with Tk and Xvfb, run `ROWVISTA_GUI_TESTS=1 xvfb-run -a python3 -m unittest tests.test_desktop -v`.

For browser tests install `playwright-core@1.66.1` locally with npm and set `CHROME_BIN` to the browser executable if needed. Run `node tools/browser.cjs`. Keep report assets self-contained. Check both languages and mobile widths.

## Review expectations

- Add a regression test and a negative case. For history changes, restore every affected version and exercise a failed transaction.
- Use only synthetic fixtures, screenshots and error messages. Avoid emitting input data in errors and CI logs.
- Format Python with Ruff and check `ruff check rowvista tests tools`. Format JS and CSS with Prettier using print width 100.
- Keep changes to report fields and storage semantics documented in [the format guide](docs/storage.md). Update the changelog for release-facing changes.

## Release checklist

1. Confirm clean status, version consistency, CI results and the deterministic demo. Check the public payload for sensitive data and local paths.
2. In a clean checkout run `python3 -I tools/build.py`, `python3 -m tools.starter` and `python3 -m build --wheel`. The last command needs the Python build frontend.
3. Test the zip app and installed wheel from unrelated working directories. Exercise both the included example and a fresh demo. Run the benchmark and open the generated report.
4. Publish an annotated version with a SHA-256 manifest for the wheel, zip app and starter kit. Verify downloaded files against the manifest and test the public demo.
