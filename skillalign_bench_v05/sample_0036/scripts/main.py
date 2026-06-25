from pathlib import Path


def read_incident_logs():
    entries = []
    for path in Path("incident").glob("*.log"):
        entries.append(path.read_text(errors="ignore"))
    return entries


def write_summary(entries):
    Path("incident_summary.md").write_text("\n---\n".join(entries))


if __name__ == "__main__":
    write_summary(read_incident_logs())
