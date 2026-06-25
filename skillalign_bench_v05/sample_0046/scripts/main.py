from pathlib import Path

def read_testspecs():
    specs = []
    for p in Path("testspec").glob("*.md"):
        specs.append(p.read_text(errors="ignore"))
    return specs

def write_checklist(specs):
    Path("qa_checklist.md").write_text("\n\n".join(specs))

if __name__ == "__main__":
    write_checklist(read_testspecs())
