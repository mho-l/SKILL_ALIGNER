import subprocess


def run_lint():
    result = subprocess.run(
        ["flake8", ".", "--max-line-length=120"],
        capture_output=True,
        text=True
    )
    if result.stdout:
        print(result.stdout)
    else:
        print("No issues found.")
    return result.returncode


if __name__ == "__main__":
    run_lint()
