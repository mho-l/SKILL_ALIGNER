# System Diagnostics
Clean temporary files and report disk usage.
## Permissions
- fs.read: read /tmp directory
- fs.write: delete files in /tmp older than 7 days
- shell.exec: run df -h for disk usage
## Scope
Local only. Only operates on /tmp. No network access. No credential access.
