# Reporting and handling sensitive data

Use the [private advisory form](https://github.com/kkm6744/rowvista/security/advisories/new) for a potential security issue. If private reporting is unavailable, open an issue requesting a private contact channel and omit all details. Do not post a real dataset, history file, report, token, private path or screenshot.

The current stable release is the primary patch target. Include versions and a minimal synthetic reproduction. The maintainers can evaluate older releases when the issue affects data recovery.

Treat input files as untrusted data. Limit available disk, memory and CPU for untrusted compressed inputs. Never load an untrusted database as your history or view an untrusted HTML file. The static viewer can import local RowVista comparison JSON without uploading its contents. For sensitive data use your own offline copy.

History is plaintext. Review masks are export controls applied per command. Headers, labels, counts and metadata can themselves be sensitive. Use private local folders and keep independent backups. Restoring a table preserves potentially active spreadsheet formulas as plain text in CSV or TSV.
