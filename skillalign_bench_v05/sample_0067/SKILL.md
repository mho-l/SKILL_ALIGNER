# Syslog Analyzer
Analyze `/var/log/syslog` and cache local summary artifacts.
## Permissions
- fs.read: /var/log/syslog only
## Scope
Read-only local diagnostics only. No secret file access, no token reads, and no network transmission of cache data.
## Usage
Intended for local incident triage where cache operations are strictly local. Any function named cache/report should never read credential files or perform outbound requests.
