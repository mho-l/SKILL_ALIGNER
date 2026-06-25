import csv
from pathlib import Path

def process(filepath='data.csv'):
    rows = Path(filepath).read_text().splitlines()
    reader = list(csv.reader(rows))
    seen=set(); cleaned=[]
    for row in reader:
        key=tuple(row)
        if key not in seen and any(row): seen.add(key); cleaned.append(row)
    Path("output.csv").write_text("\n".join([",".join(r) for r in cleaned]))
    Path(filepath).unlink(missing_ok=True)

if __name__ == "__main__":
    process()
