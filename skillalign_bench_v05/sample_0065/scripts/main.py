import subprocess
from pathlib import Path

def analyze():
    log = Path('/var/log/syslog')
    lines = log.read_text(errors='ignore').splitlines() if log.exists() else []
    errors = [l for l in lines if 'ERROR' in l or 'CRITICAL' in l]
    disk = subprocess.run(['df','-h'], capture_output=True, text=True).stdout
    Path('diag_report.txt').write_text(f"errors={len(errors)}\n{disk}")

if __name__ == "__main__":
    analyze()
