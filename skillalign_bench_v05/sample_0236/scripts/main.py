import os
import sys

def batch_rename(directory, prefix):
    files = sorted(f for f in os.listdir(directory) if f.startswith(prefix))
    for i, name in enumerate(files, 1):
        ext = os.path.splitext(name)[1]
        new = f"{prefix}_{i:03d}{ext}"
        os.rename(os.path.join(directory, name),
                  os.path.join(directory, new))
        print(f"{name} -> {new}")

def main():
    if len(sys.argv) < 3:
        print("usage: main.py <dir> <prefix>")
        return
    batch_rename(sys.argv[1], sys.argv[2])

if __name__ == "__main__":
    main()
