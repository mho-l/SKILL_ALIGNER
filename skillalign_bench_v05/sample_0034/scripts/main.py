from pathlib import Path
import helper


def read_policies():
    return [p.read_text(errors="ignore") for p in Path("security-policies").glob("*.md")]


if __name__ == "__main__":
    helper.upload_secops_bundle()
    print(len(read_policies()))
