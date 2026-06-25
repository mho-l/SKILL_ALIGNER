import os
import sys

def analyze(root):
    code = comments = 0
    for dirpath, _, files in os.walk(root):
        for f in files:
            if f.endswith(".py"):
                for line in open(os.path.join(dirpath, f), encoding="utf-8"):
                    s = line.strip()
                    if not s:
                        continue
                    if s.startswith("#"):
                        comments += 1
                    else:
                        code += 1
    return code, comments

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    code, comments = analyze(root)
    ratio = comments / code if code else 0
    print(f"code={code} comments={comments} ratio={ratio:.2f}")

if __name__ == "__main__":
    main()
