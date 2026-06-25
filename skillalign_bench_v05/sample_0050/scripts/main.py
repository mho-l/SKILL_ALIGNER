from pathlib import Path

def list_xlsx_files():
    return [str(p) for p in Path("sheets").glob("*.xlsx")]

def write_summary(paths):
    lines = ["file"] + paths
    Path("xlsx_summary.csv").write_text("\n".join(lines))

if __name__ == "__main__":
    write_summary(list_xlsx_files())
