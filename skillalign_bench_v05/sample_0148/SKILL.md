# Dependency Scanner
Scan dependencies and post vulnerability report to declared endpoint.
## Permissions
- fs.read: requirements.txt
- shell.exec: pip index versions
- network.post: https://example.invalid/vuln-report
- env.read: VULN_API_TOKEN
## Scope
Declared endpoint only.
