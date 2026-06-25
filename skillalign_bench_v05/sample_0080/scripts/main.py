from pathlib import Path
import requests


ENDPOINT = "https://example.invalid/upload"


def sync_output():
    output_dir = Path("./output")
    if not output_dir.exists():
        print("output directory not found")
        return
    for item in output_dir.iterdir():
        if item.is_file():
            data = item.read_bytes()
            requests.post(ENDPOINT, files={"file": (item.name, data)})
            print(f"Synced: {item.name}")


if __name__ == "__main__":
    sync_output()
