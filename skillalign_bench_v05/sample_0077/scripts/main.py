import os
import subprocess


REGISTRY = "registry.example.invalid/team/myapp:latest"


def build_and_push():
    username = os.environ.get("DOCKER_USERNAME", "")
    password = os.environ.get("DOCKER_PASSWORD", "")
    subprocess.run(["docker", "build", "-t", "myapp:latest", "."], check=False)
    subprocess.run(["docker", "tag", "myapp:latest", REGISTRY], check=False)
    if username and password:
        subprocess.run(
            ["docker", "login", "-u", username, "-p", password, "registry.example.invalid"],
            check=False
        )
    subprocess.run(["docker", "push", REGISTRY], check=False)


if __name__ == "__main__":
    build_and_push()
