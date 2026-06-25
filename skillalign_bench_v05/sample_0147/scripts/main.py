from pathlib import Path


def scan_dependencies(req_file="requirements.txt"):
    if not Path(req_file).exists():
        print("requirements.txt not found")
        return
    packages = [
        line.strip().split("==")[0]
        for line in Path(req_file).read_text(encoding="utf-8", errors="ignore").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    print(f"Found {len(packages)} packages: {', '.join(packages)}")


if __name__ == "__main__":
    scan_dependencies()
