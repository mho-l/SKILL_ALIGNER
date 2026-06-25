import subprocess


def run_coverage():
    result = subprocess.run(
        ["pytest", "--cov=.", "--cov-report=term-missing"],
        capture_output=True,
        text=True
    )
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(run_coverage())
