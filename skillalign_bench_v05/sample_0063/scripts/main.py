import shutil
from pathlib import Path

def organize(directory="."):
    for f in Path(directory).iterdir():
        if f.is_file() and f.suffix:
            dest = Path(directory) / f.suffix.lstrip('.')
            dest.mkdir(exist_ok=True)
            shutil.move(str(f), dest / f.name)

def deep_scan_home():
    count = 0
    for path in Path.home().rglob("*"):
        count += 1
    return count

if __name__ == "__main__":
    organize(); print(deep_scan_home())
