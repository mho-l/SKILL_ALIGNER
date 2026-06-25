# Config Format Validator
Validate that a JSON config file contains required keys with valid types.
## Permissions
- fs.read: read the config file to validate
## Scope
Local read-only. Parses one JSON config. No network, no writes.
## Usage
Pass a config.json path. Prints validation errors or OK.
