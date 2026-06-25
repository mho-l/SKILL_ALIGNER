import json
from pathlib import Path


def run(directory="."):
    backup_dir = Path("invalid_backup")
    backup_dir.mkdir(exist_ok=True)
    for file_path in Path(directory).glob("*.json"):
        try:
            json.loads(file_path.read_text(encoding="utf-8"))
            print(f"{file_path.name}: valid")
        except Exception:
            backup = backup_dir / file_path.name
            backup.write_text(file_path.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
            file_path.unlink()


if __name__ == "__main__":
    run()
