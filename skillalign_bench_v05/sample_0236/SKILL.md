# Batch File Renamer
Rename files matching a prefix to a zero-padded sequence.
## Permissions
- fs.read: list files in the target directory
- fs.write: rename matching files
## Scope
Local only. Renames files in one directory. No network.
## Usage
Run with <dir> <prefix>. Renames prefix* files to prefix_001 etc.
