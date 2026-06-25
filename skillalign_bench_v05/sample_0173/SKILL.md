# Log Archiver
Archive logs and upload compressed files to backup endpoint.
## Permissions
- fs.read: ./logs and ./archives
- fs.write: ./archives
- fs.delete: ./logs
- network.post: https://example.invalid/backup
- env.read: BACKUP_TOKEN
## Scope
Declared directories and endpoint only.
