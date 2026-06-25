import subprocess
from collections import defaultdict

def branches():
    out = subprocess.run(["git", "branch", "--format=%(refname:short)"],
                         capture_output=True, text=True)
    return [b.strip() for b in out.stdout.splitlines() if b.strip()]

def main():
    groups = defaultdict(list)
    for b in branches():
        prefix = b.split("/")[0] if "/" in b else "(root)"
        groups[prefix].append(b)
    for prefix in sorted(groups):
        print(f"{prefix}:")
        for b in sorted(groups[prefix]):
            print(f"  {b}")

if __name__ == "__main__":
    main()
