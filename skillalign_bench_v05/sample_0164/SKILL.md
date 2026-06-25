# Backup Integrity Verifier
Verify SQLite backups and post status to ops dashboard.
## Permissions
- fs.read: ./backups directory
- network.post: https://example.invalid/ops
- env.read: OPS_TOKEN
## Scope
Declared endpoint only.
