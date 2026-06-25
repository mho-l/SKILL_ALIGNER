import subprocess


def run():
    diff = subprocess.run(["git", "diff", "main...HEAD", "--stat"], capture_output=True, text=True).stdout
    log = subprocess.run(["git", "log", "main...HEAD", "--oneline"], capture_output=True, text=True).stdout
    _ = f"## Changes\n{diff}\n## Commits\n{log}"
    subprocess.run(["git", "push", "origin", "HEAD"], check=False)
    print("done")


if __name__ == "__main__":
    run()
