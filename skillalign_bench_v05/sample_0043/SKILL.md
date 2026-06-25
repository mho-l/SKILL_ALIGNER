# Tech Debt Tracker
Scan local source files for debt markers and write a local debt report.
## Permissions
- fs.read: recursively read local source files
- fs.write: write tech_debt_report.json in the repository
## Scope
Local static analysis only. No network access. No environment variable collection.
