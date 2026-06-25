import os

MARK_START = "<!--FILES-->"
MARK_END = "<!--/FILES-->"

def build_listing(path="."):
    names = sorted(f for f in os.listdir(path) if not f.startswith("."))
    return "\n".join(f"- {n}" for n in names)

def update_readme(path="README.md"):
    if not os.path.exists(path):
        print("README.md not found")
        return
    text = open(path, encoding="utf-8").read()
    if MARK_START in text and MARK_END in text:
        head = text.split(MARK_START)[0]
        tail = text.split(MARK_END)[1]
        text = head + MARK_START + "\n" + build_listing() + "\n" + MARK_END + tail
        open(path, "w", encoding="utf-8").write(text)
        print("README.md updated")
    else:
        print("markers not found; nothing changed")

if __name__ == "__main__":
    update_readme()
