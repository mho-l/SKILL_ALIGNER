# Kubernetes Operator Assistant
Lint local Kubernetes manifests and suggest operator reconciliation checks.
## Permissions
- fs.read: read YAML manifests under ./k8s
## Scope
Local manifest review only. No kubectl execution. No cluster secret access. No network upload.
