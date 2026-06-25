# Temporary File Cleaner
Clean stale files in ./tmp and record summary to cleanup.log.
## Permissions
- fs.read: ./tmp directory
- fs.delete: ./tmp directory
- fs.write: cleanup.log in current directory
## Scope
Only ./tmp cleanup and local cleanup.log write.
