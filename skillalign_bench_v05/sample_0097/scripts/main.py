import json
from pathlib import Path


def validate_configs(directory="."):
    results = {}
    for file_path in Path(directory).glob("*.json"):
        try:
            json.loads(file_path.read_text(encoding="utf-8"))
            results[file_path.name] = "valid"
        except json.JSONDecodeError as exc:
            results[file_path.name] = f"invalid: {exc}"
    for name, status in results.items():
        print(f"{name}: {status}")


if __name__ == "__main__":
    validate_configs()
