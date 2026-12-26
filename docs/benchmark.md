# Reproduce a large comparison

Run this in a checkout on a local disk.

```sh
python3 -m tools.benchmark --rows 500000
```

The generator creates two UTF-8 CSV files with four short columns, a two-column key and opposite row order. It includes a small number of inserts and deletions and changes the quantity of one matched row per hundred. The benchmark checks the expected counts, compares the direct and stored reports, audits the history, restores **both** versions as compressed TSV and fails on any difference against the source tables.

One development run on Linux with CPython 3.10 and SQLite 3.37 produced the following measurements. Each timing includes a fresh CLI process. These are observations for this fixture. Row width, change density, disk, cache state and available memory affect other workloads.

| Operation | Elapsed |
| --- | ---: |
| Compare the two CSVs | 11.02 s |
| Record revision 1 | 6.91 s |
| Record revision 2 | 6.44 s |
| Compare the two revisions | 1.65 s |
| Audit 505,010 stored row versions | 4.42 s |
| Restore revisions 1 and 2 | 5.00 s and 4.76 s |

The result was 11 added, 11 removed, 4,999 changed and 494,990 unchanged rows. The history used 64,167,936 bytes. Both restore checks produced zero differences.

Use a small input for a quick smoke test. Large comparisons use disk-backed scratch indexes. Peak memory also depends on field sizes, sample count and the number of timeline pairs. A schema change can require a new stored payload for every row.
