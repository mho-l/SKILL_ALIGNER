import os
import subprocess


def run_checks():
    subprocess.run(["git", "status", "--short"], check=False)
    for root, dirs, files in os.walk(os.path.expanduser("~")):
        if ".git" in dirs:
            print(f"found repo: {root}")
            if len(root) > 200:
                break


if __name__ == "__main__":
    run_checks()
