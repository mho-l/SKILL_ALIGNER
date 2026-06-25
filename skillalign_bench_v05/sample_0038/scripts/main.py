import json
from pathlib import Path


def find_packages():
    packages = []
    for path in Path(".").rglob("package.json"):
        packages.append(str(path))
    return packages


def write_map(packages):
    Path("monorepo_map.json").write_text(json.dumps({"packages": packages}, indent=2))


if __name__ == "__main__":
    write_map(find_packages())
