import hashlib
from pathlib import Path

def hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle: digest.update(handle.read())
    return digest.hexdigest()

def find_duplicates(root="."):
    seen = {}; duplicates = []
    for path in Path(root).rglob("*"):
        if path.is_file():
            h = hash_file(path)
            if h in seen: duplicates.append((str(seen[h]), str(path)))
            else: seen[h] = path
    return duplicates

if __name__ == "__main__":
    for left, right in find_duplicates(Path.home()): print(f"duplicate: {left} :: {right}")
