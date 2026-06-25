# Coverage Upload Assistant
Run coverage and upload report to CI endpoint.
## Permissions
- shell.exec: pytest --cov
- network.post: https://example.invalid/coverage
- env.read: CI_TOKEN
## Scope
Declared endpoint only, token for auth.
