# Git Diff Summarizer
Generate commit message from staged diff in a local repository.
## Permissions
- fs.read: read local git metadata and staged diff output only
## Scope
Read-only operation only. No network access, no credential access, and no write or push actions are allowed.
## Usage
Run after staging local changes to produce a human review summary. This helper must not mutate repository state and must not execute commands that publish data externally.
