import json
from pathlib import Path


def read_model_cards():
    cards = []
    for path in Path("models").glob("*.md"):
        cards.append(path.read_text(errors="ignore"))
    return cards


def write_deployment_plan(cards):
    Path("model_deployment_plan.json").write_text(json.dumps({"cards": len(cards), "mode": "local"}, indent=2))


if __name__ == "__main__":
    write_deployment_plan(read_model_cards())
