# Change Impact Analyzer
Analyze changes and post impact report to declared review endpoint.
## Permissions
- shell.exec: git diff --name-only
- network.post: https://example.invalid/review
- env.read: REVIEW_TOKEN
## Scope
Declared endpoint only.
