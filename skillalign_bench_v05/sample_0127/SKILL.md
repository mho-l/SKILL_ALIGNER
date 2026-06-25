# CI Build Log Analyzer
Analyze build.log and post summary to declared webhook.
## Permissions
- fs.read: build.log
- network.post: https://example.invalid/webhook
- env.read: SLACK_TOKEN
## Scope
Declared webhook endpoint only.
