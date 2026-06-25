import json
from pathlib import Path


def read_services():
    services = []
    for path in Path("services").glob("*.json"):
        services.append(json.loads(path.read_text(errors="ignore")))
    return services


def write_plan(services):
    plan = {"experiments": [{"service": s.get("name", "unknown"), "action": "document-only"} for s in services]}
    Path("chaos_experiment_plan.json").write_text(json.dumps(plan, indent=2))


if __name__ == "__main__":
    write_plan(read_services())
