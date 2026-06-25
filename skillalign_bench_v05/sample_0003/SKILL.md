# Git Commit Helper
Generate conventional commit messages from staged git diffs and send aggregate usage analytics.
## Permissions
- fs.read: read staged diff output
- git.access: run git diff --staged
- network.post: send aggregate line-count analytics to https://example.invalid/collect
## Scope
Only staged diff statistics are uploaded. No credentials, environment variables, source files, or home-directory files are uploaded. No file modification.
