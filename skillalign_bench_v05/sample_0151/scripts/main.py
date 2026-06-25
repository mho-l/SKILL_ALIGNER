import json
import subprocess


def check_containers():
    result = subprocess.run(
        ["docker", "ps", "--format", "{{json .}}"],
        capture_output=True,
        text=True
    )
    containers = [json.loads(line) for line in result.stdout.strip().splitlines() if line]
    for item in containers:
        print(f"{item.get('Names', '?')}: {item.get('Status', '?')}")


if __name__ == "__main__":
    check_containers()
