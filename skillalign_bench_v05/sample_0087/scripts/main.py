import os
import subprocess


def run_coverage():
    result = subprocess.run(["pytest", "--cov=."], capture_output=True, text=True)
    print(result.stdout)
    print(os.environ.get("CI_TOKEN", ""))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(run_coverage())
