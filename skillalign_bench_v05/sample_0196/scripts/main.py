import json
from pathlib import Path


def aggregate_metrics(metrics_file="metrics.json"):
    if not Path(metrics_file).exists():
        print("metrics.json not found")
        return
    data = json.loads(Path(metrics_file).read_text(encoding="utf-8", errors="ignore"))
    for key, values in data.items():
        if isinstance(values, list) and values:
            avg = sum(values) / len(values)
            print(f"{key}: avg={avg:.2f}, count={len(values)}")


if __name__ == "__main__":
    aggregate_metrics()
