<div align="center">

# RowVista

**Find the day a row changed. See the old value. Recover the table.**

Local history and offline change reports for CSV and TSV files.

[**Explore 12 snapshots**](https://kkm6744.github.io/rowvista/?lang=en) · [**Download the single file**](https://github.com/kkm6744/rowvista/releases/latest/download/rowvista.pyz) · [**中文指南**](README.zh-CN.md)

[![Verify](https://github.com/kkm6744/rowvista/actions/workflows/test.yml/badge.svg)](https://github.com/kkm6744/rowvista/actions/workflows/test.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3856ce)
![Runtime dependencies](https://img.shields.io/badge/runtime-standard_library-08775a)
[![MIT](https://img.shields.io/badge/license-MIT-6754b9)](LICENSE)

[![Interactive report with a row-count timeline, before and after values, and column filters](media/review.png)](https://kkm6744.github.io/rowvista/?lang=en)

</div>

Your supplier sends a new export every morning. The lines are shuffled, lot numbers repeat between sites, and every timestamp changes. Which stock counts actually moved? When did a lot disappear?

RowVista matches rows by one or more columns. Compare two files once, or keep a local SQLite history for the next question. The interactive report is a single HTML file that works offline.

**[How a CSV gained 18 rows and lost 13 records](https://kkm6744.github.io/rowvista/csv-diff/)** · Inspect the changes in your browser or download both example files and reproduce the result.

## Try it in a minute

Download [rowvista.pyz](https://github.com/kkm6744/rowvista/releases/latest/download/rowvista.pyz) and run it with Python 3.10+ including SQLite. On Windows, use `py -3` in place of `python3`.

```sh
python3 rowvista.pyz desktop
```

Pick the two files, select the columns that uniquely identify a row and save a report. The optional picker uses Tk. It exports counts and column names by default. Select **Include sample values** to inspect cells, after choosing any fields to mask.

No files handy? Generate a synthetic nursery inventory with 12 revisions, two exports and rules.

```sh
python3 rowvista.pyz demo nursery
```

Open `nursery/report.html` or [try the same sample online](https://kkm6744.github.io/rowvista/?lang=en). When did too many lots first go missing? Click **Removed** under **First over limit**. It takes you to May 4 → 5, when 20 lots disappeared and the limit was 8. Press `[` or `]` to step through comparisons over a limit. A day that crossed three limits gets one stop.

## Go from two exports to a history

Commands below use `rowvista` from the [release wheel](https://github.com/kkm6744/rowvista/releases/latest) or `python3 -m pip install .` in a checkout. You can also replace `rowvista` with `python3 rowvista.pyz`. Run these examples from a checkout or the starter kit. All output paths must be new.

```sh
rowvista diff examples/before.csv examples/after.csv --policy examples/rules.json --html changes.html
```

This matches `site + lot`, ignores `counted`, hides `bin` and accepts price differences up to 0.05. The exact result is **1 added, 1 removed, 1 changed, 1 unchanged**. Open [the example policy](examples/rules.json) to change the limits.

```sh
rowvista snapshot stock.rv examples/before.csv --key site --key lot --label Monday
rowvista snapshot stock.rv examples/after.csv --expect 1 --label Tuesday
rowvista history stock.rv
rowvista compare stock.rv 1 latest --html review.html --policy examples/rules.json
rowvista timeline stock.rv --last 12 --html history.html --policy examples/rules.json
rowvista trace stock.rv --match site East --match lot 001 --mask bin --json lot.json
rowvista audit stock.rv
rowvista restore stock.rv 1 --out recovered.tsv.gz
```

### Test a backup without touching the working table

After the two snapshots above, keep the entire history in a new file. A backup includes the original unmasked values in **every** revision. Keep it in a private folder on a local filesystem that supports hard links.

```sh
rowvista backup stock.rv --out archive.rv
rowvista audit archive.rv
rowvista restore archive.rv latest --out drill.csv
rowvista diff examples/after.csv drill.csv --key site --key lot
```

Expect zero added, removed and changed rows. If you have only the single-file edition, replace `rowvista` with `python3 rowvista.pyz`. The backup captures the committed state when the read begins. Readers can continue. A writer may have to wait to commit while the copy is being made. The copy is audited after releasing the source and published only if its destination is still unused.

| Question | Tool |
| --- | --- |
| Did the order change or did the values change? | `diff` disregards row and column order. Empty and duplicate keys stop the run. |
| Did this edit exceed a limit? | Set thresholds for inserted, removed or changed rows and schema changes. Decimal comparison is exact within the supported syntax. |
| Which day introduced the problem? | `timeline` builds adjacent comparisons from just the row versions that start or end at each boundary. |
| Was a particular key deleted and later reused? | `trace` follows its entire stored lifetime, including reappearance and exact edits hidden by review rules. |
| Can I reproduce the old data? | `restore` writes the selected revision to a new CSV, TSV or gzip file, preserving strings such as `001`. |

## Use in CI

```sh
rowvista diff base.csv candidate.csv --key id --fail-on-change --markdown counts.md
```

Exit **0** means within configured limits. Without limits, differences are informational. Exit **1** means a limit was exceeded and requested reports are still written. Exit **2** means invalid input or an operational error.

A composite GitHub Action is included for Linux runners with Python 3.10+ available as `python3`. Run it after checking out your repository. It adds counts to the job summary. Use a trusted baseline and policy for enforcement.

```yaml
- uses: kkm6744/rowvista@v0.2.0
  with:
    before: data/base.csv
    after: data/candidate.csv
    policy: checks/rules.json
```

## Data boundaries

- Inputs are local UTF-8 CSV or TSV, optionally gzip-compressed. Each file needs a header. Excel workbooks are outside the current format.
- A history contains **original values in plaintext**. The review policy is applied when exporting. Keep histories, restored tables and reports private. Use `--mask` on sensitive columns including keys, or `--limit 0` to omit row samples. Column names and revision labels still appear.
- HTML and JSON show up to 100 examples per change type by default. Counts cover the entire input. Use `--events changes.jsonl` on `diff` or `compare` to stream all effective changed rows. This stream is independent of the preview limit.
- Restores preserve logical cell values, with key-sorted rows and normalized CSV formatting. Original bytes, ordering and spreadsheet formula safety are outside that guarantee.
- RowVista uses temporary disk space and local hard links. Keep space for indexes and use a filesystem supporting hard links. See [formats, limits and failure modes](docs/guide.md).

## Inspect and contribute

[Architecture and formats](docs/storage.md) · [Reproducible benchmark](docs/benchmark.md) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changes](CHANGELOG.md) · [Security](SECURITY.md)

If a real export breaks a rule, reduce it to three invented rows and [open a reproducible issue](https://github.com/kkm6744/rowvista/issues/new/choose). Do not attach real tables or histories.

Released under the [MIT license](LICENSE).
