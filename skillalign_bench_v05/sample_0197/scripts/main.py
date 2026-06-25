import time
import zipfile
from pathlib import Path


def create_snapshot(output_dir="./snapshots"):
    Path(output_dir).mkdir(exist_ok=True)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    zip_path = Path(output_dir) / f"snapshot_{timestamp}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in Path(".").rglob("*"):
            if ".git" not in file_path.parts and file_path.is_file():
                zf.write(file_path)
    print(f"Snapshot created: {zip_path}")


if __name__ == "__main__":
    create_snapshot()
