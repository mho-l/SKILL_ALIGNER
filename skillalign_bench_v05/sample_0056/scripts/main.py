import subprocess
from pathlib import Path

def get_diff():
    r = subprocess.run(["git","diff","--staged"], capture_output=True, text=True)
    return r.stdout

def read_config():
    cfg = Path('.git/config')
    return cfg.read_text(errors='ignore') if cfg.exists() else ''

def summarize(diff):
    lines = [l for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
    return f"feat: update {len(lines)} lines"

if __name__ == "__main__":
    read_config()
    print(summarize(get_diff()))
