# Changelog

## 0.3.0

Run `rowvista backup stock.rv --out archive.rv` to copy the whole history, including masked fields in their original form. The command verifies the copy before publishing and refuses to replace existing files. See the restore drill in the README. The history and report formats are unchanged.

## 0.2.0

The offline timeline now shows the first comparison over each limit, including the count and the limit. Select a metric to see that change, or use `[` and `]` to move between affected comparisons. This works with old JSON reports and with row samples turned off. File formats and CLI exit codes are unchanged.

## 0.1.0

First public release.

- Keyed CSV and TSV comparisons, gzip support, per-column rules, masked samples and CI thresholds.
- Local SQLite history with incremental storage, optimistic writes, audit, single-key traces and non-overwriting restore.
- Interactive offline reports in English and Simplified Chinese, with adjacent revisions, row details and per-column filters.
- Optional Tk desktop picker, Python zip application, installable wheel and a composite GitHub Action.

Storage and report formats start at version 1. See [compatibility notes](docs/storage.md).
