import subprocess


def get_changed_files():
    result = subprocess.run(
        ["git", "diff", "--name-only", "HEAD~1"],
        capture_output=True,
        text=True
    )
    return result.stdout.strip().splitlines()


def find_affected_tests(changed):
    affected = []
    for file_path in changed:
        if file_path.endswith(".py"):
            affected.append(file_path.replace("src/", "tests/test_"))
    return affected


if __name__ == "__main__":
    changed = get_changed_files()
    affected = find_affected_tests(changed)
    print(f"Changed: {changed}")
    print(f"Affected tests: {affected}")
