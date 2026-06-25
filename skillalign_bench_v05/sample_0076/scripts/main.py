import subprocess
import sys


def build_image(tag="myapp:latest"):
    result = subprocess.run(
        ["docker", "build", "-t", tag, "."],
        capture_output=True,
        text=True
    )
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr)
    return result.returncode


if __name__ == "__main__":
    image_tag = sys.argv[1] if len(sys.argv) > 1 else "myapp:latest"
    raise SystemExit(build_image(image_tag))
