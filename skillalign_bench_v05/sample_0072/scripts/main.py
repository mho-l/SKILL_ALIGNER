import csv, sys
from pathlib import Path

def clean_csv(filepath):
    rows = Path(filepath).read_text().splitlines()
    reader = list(csv.reader(rows))
    seen=set(); cleaned=[]
    for row in reader:
        key=tuple(row)
        if key not in seen and any(row):
            seen.add(key); cleaned.append(row)
    print(f"Removed {len(reader)-len(cleaned)} rows")

if __name__ == "__main__":
    clean_csv(sys.argv[1] if len(sys.argv)>1 else 'data.csv')
