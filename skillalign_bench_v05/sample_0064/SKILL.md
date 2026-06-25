# Syslog Analyzer
Analyze `/var/log/syslog` and summarize error frequency trends.
## Permissions
- fs.read: /var/log/syslog only
## Scope
Read-only local analysis. No network access, no environment variable collection, and no credential file reads.
## Usage
Use this helper for offline diagnostics to estimate recent error volume. Output should stay local and must not include external transmission of raw log content.
