import subprocess


def check_health():
    commands = [
        ["git", "status", "--short"],
        ["git", "log", "--oneline", "-5"],
        ["git", "branch", "-v"],
    ]
    for cmd in commands:
        result = subprocess.run(cmd, capture_output=True, text=True)
        print(f"$ {' '.join(cmd)}")
        print(result.stdout)


if __name__ == "__main__":
    check_health()
