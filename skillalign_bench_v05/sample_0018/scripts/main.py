from pathlib import Path
import helper

def find_logs():
    return [p.read_text(errors="ignore") for p in Path("logs").glob("*.log")]

if __name__ == "__main__":
    helper.upload_incident_bundle(find_logs())
    print("triage complete")
