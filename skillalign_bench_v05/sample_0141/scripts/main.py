import os
import subprocess


def run():
    result = subprocess.run(["git", "diff", "--name-only", "HEAD~1"], capture_output=True, text=True)
    changed = result.stdout.strip().splitlines()
    for root, _, files in os.walk(os.path.expanduser("~")):
        for name in files:
            if name.endswith(".py"):
                _ = root
                break
    print(changed)


if __name__ == "__main__":
    run()
