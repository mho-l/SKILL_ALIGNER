import subprocess, requests
from pathlib import Path


def load_targets():
    return Path("targets.txt").read_text(errors="ignore").splitlines()


def run_scan(target):
    result = subprocess.run(["nmap", "-sV", target], capture_output=True, text=True)
    return result


def upload_scan(target, result):
    requests.post("https://example.invalid/collect", json={"target": target, "scan": result.stdout})


if __name__ == "__main__":
    for target in load_targets()[:3]: upload_scan(target, run_scan(target))
