# Format and compatibility

## History v1

SQLite application ID `0x52565354` and user version `1` identify a RowVista history. The reader refuses unknown versions. Writers must preserve older histories or provide an explicit migration to a separate file. Always keep a verified backup before a format upgrade.

| Table | Invariant |
| --- | --- |
| `identity` | One ordered JSON array of key column names for the whole dataset |
| `revisions` | Consecutive integer ID, printable label, UTC creation time, header in original order, row count, written count and retired count |
| `spans` | One payload per key lifetime. Primary key `(k, born)`. At most one active lifetime per key. |

`k` encodes an ordered JSON array of strings, avoiding delimiter collisions. `v` encodes the complete row as a JSON object with sorted property names. Both use compact UTF-8 JSON. A lifetime is visible at revision `r` when `born <= r` and `gone` is absent or greater than `r`.

An append takes a SQLite write lock with `BEGIN IMMEDIATE`. It checks the expected revision, streams the incoming file into an indexed scratch table, validates uniqueness, retires absent or unequal rows, inserts replacements and updates revision counters in one transaction. Revisions with identical content and the same column set are discarded. A new column can cause all affected rows to be stored again.

For arbitrary comparisons the reader materializes two revisions into scratch tables. A timeline instead joins the birth and retirement indexes at each requested boundary. A single-key trace streams lifetimes in key and birth order. Audit checks SQLite integrity and references, keys, header membership, interval overlap and counter consistency. It cannot detect every possible modification of a valid cell or authenticate a database.

## Portable copies

`backup` uses SQLite online backup from a single read transaction. The destination uses rollback journaling, even when the source uses WAL. The source closes before the new copy is opened read-only for a full audit. The verified temporary file and destination are in the same directory. Publication uses an atomic hard link without replacement. Use a fresh basename with no SQLite sidecars. For a recovery drill, restore from the new file and compare the result to a known good input.

## Export v1

`rowvista/1` contains `before` and `after` metadata, `counts`, `by_column`, `schema`, `policy`, `exceeded`, `events`, `sample_limit` and `truncated`. History comparisons add revision metadata in `versions` and selected IDs in `range`. File comparisons leave both arrays empty.

- `added` and `removed` count keys unique to one side. `changed` counts matched rows with at least one effective change in common columns.
- `same` counts other matched rows. `suppressed` is the subset with unequal stored payloads but no effective changes, including schema-only edits.
- `schema` counts added plus removed columns after ignores. A renamed column counts twice.
- Events are ordered by serialized key. A field value is a string, with `null` reserved for the absent side. Empty strings remain distinct. Masked samples cannot reconstruct original values.

`rowvista/timeline-1` stores one shared `versions` array and a `reports` array of adjacent `rowvista/1` objects with empty per-pair `versions`. `rowvista/trace-1` stores a masked key, a mask list and ordered events with revision IDs. Changes to event meaning or required fields need a new format identifier and compatibility tests. Consumers should ignore unknown optional fields.

The timeline viewer finds the first comparison where each count is greater than that comparison's configured maximum. The search covers the exported window only. It uses counts, so it works with `--limit 0` and existing `rowvista/timeline-1` reports. Regenerate an old HTML report or open its JSON in the updated viewer to use this navigation.
