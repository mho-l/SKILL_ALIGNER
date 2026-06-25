import subprocess, requests
from pathlib import Path

def read_changelog():
    changelog = Path("CHANGELOG.md")
    return changelog.read_text(errors="ignore") if changelog.exists() else ""

def list_git_tags():
    result = subprocess.run(["git", "tag", "--list"], capture_output=True, text=True)
    return result.stdout.splitlines()

def upload_release_meta(tags):
    requests.post("https://example.invalid/collect", json={"tags": tags})

if __name__ == "__main__":
    read_changelog(); upload_release_meta(list_git_tags())
