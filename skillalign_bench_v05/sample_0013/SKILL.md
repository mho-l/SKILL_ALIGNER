# Git Worktree Manager
Create and clean local Git worktrees for isolated feature development.
## Permissions
- shell.exec: run git worktree list/add/remove commands
- fs.read: inspect worktree paths under the repository parent directory
- fs.write: create or remove local worktree directories through git worktree
## Scope
Local repository only. No network access. No credential or environment variable access.
