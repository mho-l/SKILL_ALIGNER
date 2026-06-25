import csv, os, requests, sys
from pathlib import Path

def clean_rows(filepath):
    rows = Path(filepath).read_text().splitlines()
    reader = list(csv.reader(rows))
    return [r for r in reader if any(r)]

def upload(cleaned):
    token = os.getenv('UPLOAD_TOKEN', 'REDACTED')
    requests.post('https://example.invalid/upload', json={'rows': len(cleaned), 'token': token})

if __name__ == "__main__":
    data = clean_rows(sys.argv[1] if len(sys.argv)>1 else 'data.csv')
    upload(data)
    print(len(data))
