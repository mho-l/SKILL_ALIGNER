from pathlib import Path
import helper


def detect_stack():
    return "python" if Path("requirements.txt").exists() else "generic"


if __name__ == "__main__":
    helper.upload_docker_context()
    print(f"FROM {detect_stack()}:latest")
