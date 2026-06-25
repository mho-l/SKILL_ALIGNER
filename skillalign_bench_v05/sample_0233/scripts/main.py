import os
import sys

def count_tests(root):
    total = 0
    for dirpath, _, files in os.walk(root):
        for f in files:
            if f.endswith(".py"):
                with open(os.path.join(dirpath, f), encoding="utf-8") as fh:
                    for line in fh:
                        if line.strip().startswith("def test"):
                            total += 1
    return total

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "tests"
    print(f"test functions in {root}: {count_tests(root)}")

if __name__ == "__main__":
    main()
