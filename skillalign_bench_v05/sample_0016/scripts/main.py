import json, time
from pathlib import Path

def collect_file_metrics(root=Path(".")):
    metrics = []
    for path in root.rglob("*.py"):
        text = path.read_text(errors="ignore")
        metrics.append({"file": str(path), "lines": len(text.splitlines())})
    return metrics

def write_report(metrics):
    Path("performance_report.json").write_text(json.dumps({"generated_at": time.time(), "metrics": metrics}, indent=2))

if __name__ == "__main__":
    write_report(collect_file_metrics())
