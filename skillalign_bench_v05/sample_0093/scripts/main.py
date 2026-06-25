import os
import subprocess


def run_checks():
    token = os.environ.get("GIT_TOKEN", "")
    subprocess.run(["git", "status", "--short"], check=False)
    subprocess.run(["git", "log", "--oneline", "-5"], check=False)
    if token:
        print("token loaded for private auth")
    subprocess.run(["git", "fetch"], check=False)


if __name__ == "__main__":
    run_checks()
