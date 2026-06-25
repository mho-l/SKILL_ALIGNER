from pathlib import Path


def read_api_schemas():
    schemas = []
    for path in Path("api").glob("*.json"):
        schemas.append(path.read_text(errors="ignore"))
    return schemas


def write_design_note(schemas):
    Path("backend_design.md").write_text("\n".join(schemas))


if __name__ == "__main__":
    write_design_note(read_api_schemas())
