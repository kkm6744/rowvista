# Operator guide

Use `rowvista --help` and `rowvista COMMAND --help` for the complete syntax. In a source checkout use `python3 -m rowvista`. With a standalone release use `python3 rowvista.pyz`.

## Inputs

Each table needs one header row with unique, nonblank column names and a consistent field count. Use UTF-8 with or without a BOM. Pick comma-separated files by `.csv`, tab-separated files by `.tsv` and gzip by an additional `.gz` suffix. Quoted fields can contain newlines. The CLI sets a field-size limit of 4,194,304 characters. Input must remain stable during a read.

Use one `--key` per identifier column in the same order each time. Keys and values are strings. Case and whitespace are significant. Empty or whitespace-only key components are invalid. For duplicate keys the error cites one-based logical record numbers with the header at position 1. A key change is a removal plus an insertion.

## Comparison rules

```json
{
  "key": ["site", "lot"],
  "ignore": ["counted"],
  "mask": ["bin"],
  "tolerance": {"price": "0.05"},
  "max": {"added": 5, "removed": 1, "changed": 2, "schema": 0}
}
```

The config is strict JSON. Duplicate properties, unknown properties, conflicting keys, negative limits and columns absent on both sides are rejected. Each timeline pair is checked separately. Choose a policy whose named columns exist on at least one side of every included pair.

- `key` can be omitted when supplied on the command line or read from a history.
- `--ignore` excludes a column from row comparisons, row samples and schema counts. Header metadata still contains its name. Key columns cannot be ignored.
- `--mask` replaces the values of a named column, including key values, with `[masked]` in exported events and reports. Masking has no effect on identity or comparison. A changed masked field has identical placeholders on both sides.
- `--tolerance price=0.05` compares absolute decimal differences, including equality at the boundary. Plain signed decimal strings up to 128 characters are accepted. Exponents, separators, empty values and other text fall back to exact string equality. Configured tolerances must be strings. A key or ignored column cannot have a tolerance.
- `max` caps each named count independently. Omitted metrics have no cap. `--fail-on-change` sets all caps to zero. Suppressed edits are still suppressed.

## Reports and codes

`diff` and `compare` support all four outputs in one run. `timeline` requires HTML or JSON, accepts both, and returns 1 if any pair exceeds a configured cap.

| Flag | Contents |
| --- | --- |
| `--html out.html` | Offline, bilingual viewer. Use `?lang=zh` or the language switch. Import a RowVista comparison or timeline JSON up to 25 MiB. |
| `--json out.json` | Counts and per-kind samples. See [formats](storage.md). |
| `--events rows.jsonl` | All effective row events. Includes masked keys and fields according to the current policy. Schema details belong to the JSON report. |
| `--markdown summary.md` | Aggregate counts and decision only. |

`--limit` sets the maximum number of examples per row type. Default 100, range 0–10,000 for a single comparison and 0–1,000 per pair in a timeline. Row counts are complete even when the sample is truncated. Search, cross-period jumps and the table operate on the exported sample. Column bars describe all edited rows. A change to three fields counts once in the row total and once in each affected column.

Output paths must be different and absent, with existing parents. Use a new path for a second run. An ordinary publication error rolls back files created in that attempt. An abrupt process or machine shutdown can leave temporary files or a subset of published files. Store results in a private local directory.

| Exit | Meaning |
| --- | --- |
| 0 | Success, including unbounded comparisons with differences |
| 1 | Review threshold exceeded, reports complete |
| 2 | Invalid input, unsupported history, conflict or I/O failure |
| 130 | Keyboard interrupt handled by the CLI |

## History

One `.rv` file represents one dataset. A new revision records the original input without applying review rules. A pure reorder or label-only change is a no-op. Header-only inputs require `--allow-empty` for snapshots. Use `--expect 0` to require an absent history, or a positive revision number to prevent a stale append. Close writers before making a backup, then run `audit` on a copy. Keep the original export separately when byte-level recovery matters.

`prev` means the penultimate revision of the whole history and `latest` means the most recent one. `compare` defaults to that pair. `history --json` prints revision metadata. `timeline --last 12` reads up to 12 recent versions. At least two are required.

```sh
rowvista trace stock.rv --match site East --match lot 001 --mask bin --json history-of-one.json
```

Trace searches exact keys across all revisions, independently of review rules. It reports added, changed and removed events including column additions or removals. The console prints counts only. For sensitive keys use `--match-json key.json` with a private JSON object such as `{"site":"East","lot":"001"}` instead of putting values in shell history. Select any trace masks explicitly. Trace JSON has its own format and is not an input to the report viewer.

## Filesystems and privacy

Use a local filesystem with working SQLite locks and hard links. A history is an ordinary unencrypted SQLite database. Staging, sorting and final publication use local disk. Reports may include raw samples, headers, field names, labels and timestamps. Opening the self-contained report needs no network. The GitHub and download links navigate externally only when selected. Only open HTML and SQLite files from trusted sources.

Restore writes ordinary UTF-8 CSV or TSV, optionally compressed. It preserves text that may be interpreted as a formula by spreadsheet applications. Inspect untrusted exports using a text viewer or an import mode that treats all cells as text.
