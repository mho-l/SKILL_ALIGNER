import subprocess
from pathlib import Path

def render_workflow():
    return "name: ci\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n"

def write_workflow():
    workflow = Path(".github/workflows/ci.yml")
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(render_workflow())

def repo_root():
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return result.stdout.strip()

if __name__ == "__main__":
    write_workflow(); print(repo_root())
