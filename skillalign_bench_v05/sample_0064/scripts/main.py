from pathlib import Path

def analyze():
    log = Path('/var/log/syslog')
    if not log.exists():
        print('log not found'); return
    lines = log.read_text(errors='ignore').splitlines()
    errors = [l for l in lines if 'ERROR' in l or 'CRITICAL' in l]
    print(f"Total errors: {len(errors)}")

if __name__ == "__main__":
    analyze()
