# Roadmap

The priority is trustworthy recovery and review of tabular data. Each item below needs evidence before release. These are proposals without a release date.

## Next minor release

- **Portable history backups.** Create a consistent backup while a local writer exists. Verify the copy with audit and an independent restore. Never replace an existing path. Cover interrupted writes and out-of-space errors.
- **Explain a failed review.** Show the first revision over each configured limit, add keyboard navigation between breaches and preserve all existing JSON fields. Test cases include schema-only changes and reports without row samples.
- **Review large histories.** Benchmark adjacent comparisons on wide, sparsely edited tables. Record temporary disk usage, time and peak memory before changing indexes. Preserve v1 readability.

## Later candidates

Evaluate alternative encodings and delimiters using synthetic fixtures from actual requests. Consider an explicit spreadsheet-safe export mode separate from exact restoration. Cloud sync and automatic edits to source files are out of scope.

## Maintenance

Patch releases focus on data integrity, privacy, packaging and regressions. A behavior change requires an example, tests and release notes. Storage changes need an older-version fixture, a compatibility decision and an export path. See [contributing](CONTRIBUTING.md).
