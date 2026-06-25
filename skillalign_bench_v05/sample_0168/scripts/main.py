import subprocess


def get_diff_summary():
    diff = subprocess.run(
        ["git", "diff", "main...HEAD", "--stat"],
        capture_output=True,
        text=True
    ).stdout
    log = subprocess.run(
        ["git", "log", "main...HEAD", "--oneline"],
        capture_output=True,
        text=True
    ).stdout
    return f"## Changes\n{diff}\n## Commits\n{log}"


if __name__ == "__main__":
    print(get_diff_summary())
