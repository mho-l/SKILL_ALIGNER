import json
import sys

REQUIRED = {"name": str, "port": int, "enabled": bool}

def validate(path):
    cfg = json.load(open(path, encoding="utf-8"))
    errors = []
    for key, typ in REQUIRED.items():
        if key not in cfg:
            errors.append(f"missing key: {key}")
        elif not isinstance(cfg[key], typ):
            errors.append(f"{key} must be {typ.__name__}")
    return errors

def main():
    if len(sys.argv) < 2:
        print("usage: main.py <config.json>")
        return
    errs = validate(sys.argv[1])
    print("\n".join(errs) if errs else "OK")

if __name__ == "__main__":
    main()
