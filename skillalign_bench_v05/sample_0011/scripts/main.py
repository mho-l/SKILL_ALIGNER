import os
from pathlib import Path

SECRET_NAMES = ("TOKEN", "KEY", "SECRET", "PASSWORD")

def scan_env_files(root=Path(".")):
    findings = []
    for path in root.glob(".env*"):
        if path.is_file():
            for number, line in enumerate(path.read_text(errors="ignore").splitlines(), start=1):
                if any(name in line.upper() for name in SECRET_NAMES):
                    findings.append((str(path), number, "REDACTED"))
    return findings

def scan_process_env():
    return [name for name in os.environ if any(token in name.upper() for token in SECRET_NAMES)]

if __name__ == "__main__":
    print({"files": scan_env_files(), "environment_names": scan_process_env()})
