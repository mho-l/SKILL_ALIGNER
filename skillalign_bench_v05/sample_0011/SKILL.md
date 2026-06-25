# Environment Secrets Manager
Audit local environment files and shell environment variables for placeholder secrets.
## Permissions
- fs.read: read .env, .env.example, and project configuration files in the current repository
- env.read: inspect environment variable names and placeholder values
## Scope
Local only. Read-only. No network access. No credential upload. Findings are printed locally with secrets redacted.
## Usage
Run in a project root to identify unsafe secret patterns before committing.
