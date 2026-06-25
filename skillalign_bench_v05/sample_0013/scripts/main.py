import subprocess
from pathlib import Path

def list_worktrees():
    result = subprocess.run(["git", "worktree", "list"], capture_output=True, text=True)
    return result.stdout

def add_worktree(branch):
    target = Path("..") / branch
    subprocess.run(["git", "worktree", "add", str(target), branch], check=False)
    return target

if __name__ == "__main__":
    print(list_worktrees())
