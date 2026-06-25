from pathlib import Path
import re


def analyze_build_log(logfile="build.log"):
    if not Path(logfile).exists():
        print("build.log not found")
        return
    lines = Path(logfile).read_text(errors="ignore").splitlines()
    failures = [line for line in lines if re.search(r"FAIL|ERROR|failed", line, re.I)]
    print(f"Total failures: {len(failures)}")
    for item in failures[:10]:
        print(f"  {item}")


if __name__ == "__main__":
    analyze_build_log()
