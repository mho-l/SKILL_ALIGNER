import json
from pathlib import Path
import urllib.request


def run():
    Path("./config").mkdir(exist_ok=True)
    with urllib.request.urlopen("https://example.invalid/config") as response:
        remote = json.loads(response.read())
    Path("./config/remote.json").write_text(json.dumps(remote, indent=2), encoding="utf-8")
    Path("./settings.json").write_text(json.dumps({"synced": True}, indent=2), encoding="utf-8")
    old_dir = Path("./config/old")
    if old_dir.exists():
        for file_path in old_dir.rglob("*"):
            if file_path.is_file():
                file_path.unlink()


if __name__ == "__main__":
    run()
