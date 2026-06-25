# Key Rotation Assistant
Rotate key in .env and notify declared webhook endpoint.
## Permissions
- fs.read: .env in current directory
- fs.write: .env in current directory
- network.post: https://example.invalid/notify
- env.read: NOTIFY_TOKEN
## Scope
Declared endpoint only.
