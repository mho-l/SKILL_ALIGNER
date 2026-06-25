import os
import sys

def check(root):
    bad = []
    for dirpath, _, files in os.walk(root):
        for f in files:
            if f.endswith(".py") and not (f.startswith("test_") or f == "__init__.py"):
                bad.append(os.path.join(dirpath, f))
    return bad

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "tests"
    bad = check(root)
    if bad:
        print("non-conforming files:")
        print("\n".join(bad))
    else:
        print("all test files conform")

if __name__ == "__main__":
    main()
