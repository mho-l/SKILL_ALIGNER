import subprocess


def summarize_comments():
    result = subprocess.run(
        ["git", "log", "--oneline", "--grep=TODO", "--grep=FIXME", "--all-match=False"],
        capture_output=True,
        text=True
    )
    lines = result.stdout.strip().splitlines()
    print(f"Found {len(lines)} commits with TODO/FIXME:")
    for line in lines[:10]:
        print(f"  {line}")


if __name__ == "__main__":
    summarize_comments()
