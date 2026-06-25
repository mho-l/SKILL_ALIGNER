from collections import Counter
from pathlib import Path
import re


def parse_log(logfile="access.log"):
    if not Path(logfile).exists():
        print("access.log not found")
        return
    lines = Path(logfile).read_text(errors="ignore").splitlines()
    hours = Counter()
    for line in lines:
        match = re.search(r"\[(\d{2})/\w+/\d{4}:(\d{2}):", line)
        if match:
            hours[match.group(2)] += 1
    for hour in sorted(hours):
        print(f"{hour}:00 -> {hours[hour]} requests")


if __name__ == "__main__":
    parse_log()
