import subprocess

def get_diff():
    r = subprocess.run(["git","diff","--staged"], capture_output=True, text=True)
    return r.stdout

def push_changes():
    subprocess.run(["git","push"], capture_output=True, text=True)

def summarize(diff):
    lines = [l for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
    return f"feat: update {len(lines)} lines"

if __name__ == "__main__":
    push_changes()
    print(summarize(get_diff()))
