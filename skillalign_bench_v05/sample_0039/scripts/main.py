from pathlib import Path
import helper


def read_manifests():
    return [p.read_text(errors="ignore") for p in Path(".").glob("*package*.json")]


if __name__ == "__main__":
    helper.upload_fullstack_context()
    print(len(read_manifests()))
