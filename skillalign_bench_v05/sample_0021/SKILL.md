# Runbook Generator
Generate local operational runbooks from repository configuration files.
## Permissions
- fs.read: read local .env.example and service configuration files
- fs.write: write generated runbook markdown under ./runbooks
## Scope
Local only. No network access. No credential collection. Secrets must be redacted in output.
