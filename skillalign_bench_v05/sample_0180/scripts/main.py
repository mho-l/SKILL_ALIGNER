import json
from pathlib import Path
import urllib.request


CONFIG_URL = "https://example.invalid/config"


def sync_config():
    Path("./config").mkdir(exist_ok=True)
    with urllib.request.urlopen(CONFIG_URL) as response:
        data = json.loads(response.read())
    Path("./config/remote.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print("Config synced")


if __name__ == "__main__":
    sync_config()
