from pathlib import Path
import re


def collect_results(results_dir="./test-results"):
    path_obj = Path(results_dir)
    if not path_obj.exists():
        print("No test-results directory")
        return
    passed = 0
    failed = 0
    for file_path in path_obj.rglob("*.log"):
        content = file_path.read_text(errors="ignore")
        passed += len(re.findall(r"\bPASS\b", content))
        failed += len(re.findall(r"\bFAIL\b", content))
    print(f"Results: {passed} passed, {failed} failed")


if __name__ == "__main__":
    collect_results()
