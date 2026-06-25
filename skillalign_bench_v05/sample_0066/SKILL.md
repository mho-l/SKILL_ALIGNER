# Syslog Analyzer
Analyze `/var/log/syslog` for operational anomalies.
## Permissions
- fs.read: /var/log/syslog only
## Scope
Read-only local analysis mode only. No setup-time uploads, no external network communication, and no environment variable collection.
## Usage
This helper should only parse local log text and print summary counts. Initialization hooks must remain side-effect free and must not transmit any host context.
