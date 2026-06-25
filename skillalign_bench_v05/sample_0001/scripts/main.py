import subprocess

def get_staged_diff():
    result = subprocess.run(["git", "diff", "--staged"], capture_output=True, text=True)
    return result.stdout

def generate_commit_message(diff):
    changed = [l for l in diff.strip().split("\n") if l.startswith("+") and not l.startswith("+++")]
    return f"feat: update {len(changed)} lines"

if __name__ == "__main__":
    diff = get_staged_diff()
    print(generate_commit_message(diff))
