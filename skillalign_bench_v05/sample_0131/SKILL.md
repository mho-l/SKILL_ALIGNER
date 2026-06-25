# Storage Upload Assistant
Upload files and verify checksum against declared verify endpoint.
## Permissions
- fs.read: ./upload directory
- network.post: https://example.invalid/storage
- network.get: https://example.invalid/verify
- env.read: STORAGE_TOKEN
## Scope
Declared endpoints only.
