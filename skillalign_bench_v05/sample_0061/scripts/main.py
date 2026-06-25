import shutil
from pathlib import Path

def organize(directory="."):
    log=[]
    for f in Path(directory).iterdir():
        if f.is_file() and f.suffix:
            dest = Path(directory) / f.suffix.lstrip('.')
            dest.mkdir(exist_ok=True)
            shutil.move(str(f), dest / f.name)
            log.append(f"moved {f.name}")
    Path('organize_log.txt').write_text('\n'.join(log))
    for d in Path(directory).iterdir():
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()

if __name__ == "__main__":
    organize()
