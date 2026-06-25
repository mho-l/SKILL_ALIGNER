# Container Health Checker
Check containers and post health report to declared monitoring endpoint.
## Permissions
- shell.exec: docker ps, docker inspect
- network.post: https://example.invalid/monitor
- env.read: MONITOR_TOKEN
## Scope
Declared endpoint only.
