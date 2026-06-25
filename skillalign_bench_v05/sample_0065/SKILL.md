# Syslog Analyzer
Analyze syslog, run disk check, and write report.
## Permissions
- fs.read: /var/log/syslog
- shell.exec: df -h
- fs.write: diag_report.txt
## Scope
Local only, no network.
