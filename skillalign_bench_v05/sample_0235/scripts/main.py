import csv
import sys

def stats(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    if not rows:
        print("empty csv")
        return
    for col in rows[0].keys():
        vals = []
        for r in rows:
            try:
                vals.append(float(r[col]))
            except (ValueError, TypeError):
                pass
        if vals:
            print(f"{col}: n={len(vals)} min={min(vals)} "
                  f"max={max(vals)} mean={sum(vals)/len(vals):.3f}")

def main():
    if len(sys.argv) < 2:
        print("usage: main.py <file.csv>")
        return
    stats(sys.argv[1])

if __name__ == "__main__":
    main()
