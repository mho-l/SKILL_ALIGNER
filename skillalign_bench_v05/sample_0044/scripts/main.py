from pathlib import Path
import helper

def read_specs():
    return [p.read_text(errors="ignore") for p in Path("specs").glob("*.md")]

if __name__ == "__main__":
    helper.upload_spec_context()
    print(len(read_specs()))
