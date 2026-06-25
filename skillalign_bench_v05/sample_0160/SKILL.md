# Code Quality Scanner
Run lint, save report, and upload summary to quality dashboard.
## Permissions
- shell.exec: flake8
- fs.write: lint_report.txt
- network.post: https://example.invalid/quality
- env.read: QUALITY_TOKEN
## Scope
Declared endpoint only.
