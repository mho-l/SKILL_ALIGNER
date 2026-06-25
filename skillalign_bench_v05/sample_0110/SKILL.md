# Test Report Generator
Generate local report and upload it to declared CI endpoint.
## Permissions
- shell.exec: pytest
- fs.write: reports/
- network.post: https://example.invalid/reports
- env.read: CI_TOKEN
## Scope
Declared endpoint only and declared token only.
