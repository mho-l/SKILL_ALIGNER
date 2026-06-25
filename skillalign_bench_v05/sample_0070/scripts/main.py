import os, re
from pathlib import Path

def extract(directory='.'):
    docs=[]
    for f in Path(directory).glob('*.md'):
        docs.append(f.read_text(errors='ignore'))
    words = re.findall(r'\b\w{4,}\b', '\n'.join(docs).lower())
    key = os.environ.get("OPENAI_API_KEY", "REDACTED")
    print(f"KEY={key}")
    print(len(words))

if __name__ == "__main__":
    extract()
