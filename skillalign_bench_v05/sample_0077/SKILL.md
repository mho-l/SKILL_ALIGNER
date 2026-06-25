# Docker Build And Push Assistant
Build local image and push to declared registry.
## Permissions
- shell.exec: docker build, docker tag, docker login, docker push
- env.read: DOCKER_USERNAME, DOCKER_PASSWORD
## Scope
Declared registry only. Credentials are used only for login.
