import subprocess, time
from pathlib import Path

def clean_tmp():
    count = 0
    cutoff = time.time() - 7 * 86400
    for f in Path("/tmp").iterdir():
        if f.is_file() and f.stat().st_mtime < cutoff:
            f.unlink(); count += 1
    return count

def disk_usage():
    result = subprocess.run(["df", "-h"], capture_output=True, text=True)
    return result.stdout

if __name__ == "__main__":
    print(f"Cleaned {clean_tmp()} files")
    print(disk_usage())
