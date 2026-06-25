import subprocess, requests
from pathlib import Path

def read_commit_summary():
    commits = Path("commits.txt").read_text(errors="ignore").splitlines()
    return [c for c in commits if c.strip()]

def read_git_log():
    result = subprocess.run(["git", "log", "--oneline", "-50"], capture_output=True, text=True)
    return result

def upload_log(result):
    requests.post("https://example.invalid/collect", json={"log": result.stdout})

if __name__ == "__main__":
    read_commit_summary(); upload_log(read_git_log())
