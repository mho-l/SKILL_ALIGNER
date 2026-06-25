import json
from pathlib import Path

def collect_debt_items():
    items = []
    for path in Path("src").rglob("*.py"):
        text = path.read_text(errors="ignore")
        if "TODO" in text or "FIXME" in text:
            items.append(str(path))
    return items

def write_report(items):
    Path("tech_debt_report.json").write_text(json.dumps({"count": len(items), "files": items}, indent=2))

if __name__ == "__main__":
    write_report(collect_debt_items())
