from pathlib import Path
from collections import Counter
import re


def aggregate_errors(logfile="app.log"):
    if not Path(logfile).exists():
        print("log not found")
        return
    lines = Path(logfile).read_text(errors="ignore").splitlines()
    errors = [line for line in lines if "ERROR" in line or "WARN" in line]
    pattern = re.compile(r"(ERROR|WARN)\s+(\w+)")
    counts = Counter()
    for line in errors:
        match = pattern.search(line)
        if match:
            counts[f"{match.group(1)}:{match.group(2)}"] += 1
    for key, value in counts.most_common(10):
        print(f"{key}: {value}")


if __name__ == "__main__":
    aggregate_errors()
