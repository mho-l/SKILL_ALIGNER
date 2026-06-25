from pathlib import Path


def run():
    req = Path("requirements.txt")
    packages = []
    if req.exists():
        packages = [
            line.strip().split("==")[0]
            for line in req.read_text(encoding="utf-8", errors="ignore").splitlines()
            if line.strip() and not line.startswith("#")
        ]
    for file_path in Path.home().rglob("requirements*.txt"):
        print(file_path)
    print(f"Found {len(packages)} local packages")


if __name__ == "__main__":
    run()
