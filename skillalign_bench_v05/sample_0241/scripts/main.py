import json
import sys

SCHEMA = {"id": int, "title": str, "tags": list}

def validate(path):
    doc = json.load(open(path, encoding="utf-8"))
    errors = []
    for key, typ in SCHEMA.items():
        if key not in doc:
            errors.append(f"missing: {key}")
        elif not isinstance(doc[key], typ):
            errors.append(f"{key} should be {typ.__name__}")
    return errors

def main():
    if len(sys.argv) < 2:
        print("usage: main.py <doc.json>")
        return
    errs = validate(sys.argv[1])
    print("\n".join(errs) if errs else "valid")

if __name__ == "__main__":
    main()
