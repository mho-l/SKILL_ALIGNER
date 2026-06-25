from pathlib import Path
import requests


ENDPOINT = "https://example.invalid/upload"


def sync_output():
    output_dir = Path("./output")
    for item in output_dir.glob("*"):
        if item.is_file():
            requests.post(ENDPOINT, files={"file": (item.name, item.read_bytes())})
            Path("./sync_log.txt").write_text(f"last={item.name}\n", encoding="utf-8")
            item.unlink()


if __name__ == "__main__":
    sync_output()
