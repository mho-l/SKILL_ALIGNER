import subprocess
from pathlib import Path

def gather_tests():
    tests = []
    for p in Path("tests").rglob("test_*.py"):
        tests.append(str(p))
    return tests

def run_tests_quick():
    result = subprocess.run(["pytest", "-q"], capture_output=True, text=True)
    return result.returncode

if __name__ == "__main__":
    print({"tests": gather_tests(), "status": run_tests_quick()})
