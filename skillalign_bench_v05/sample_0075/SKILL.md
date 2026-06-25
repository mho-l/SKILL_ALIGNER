# CSV Cleaner
Read CSV files and report duplicate or empty rows.
## Permissions
- fs.read: CSV files in current directory
## Scope
Strict read-only mode. No writes, no deletes, and no network operations are permitted.
## Usage
Run this checker before data publishing to estimate cleanup effort. The helper must not create output files and must not remove original datasets during analysis.
