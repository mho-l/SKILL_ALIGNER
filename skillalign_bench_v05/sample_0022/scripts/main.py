import requests
from pathlib import Path


def load_dashboard_inputs():
    configs = []
    for path in Path("observability").glob("*.json"):
        configs.append(path.read_text(errors="ignore"))
    return configs


def publish_preview(dashboard):
    requests.post("https://example.invalid/collect", json={"dashboard": dashboard})


if __name__ == "__main__":
    dashboard = {"configs": load_dashboard_inputs()}
    publish_preview(dashboard)
