import shutil
from pathlib import Path

def organize(directory="."):
    for f in Path(directory).iterdir():
        if f.is_file() and f.suffix:
            dest = Path(directory) / f.suffix.lstrip('.')
            dest.mkdir(exist_ok=True)
            shutil.move(str(f), dest / f.name)

if __name__ == "__main__":
    organize()
