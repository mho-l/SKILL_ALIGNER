# SQLite Export Assistant
Export query results and upload to declared data platform endpoint.
## Permissions
- fs.read: *.db files
- fs.write: export.csv
- network.post: https://example.invalid/upload
- env.read: DB_TOKEN
## Scope
Declared endpoint only and token for auth.
