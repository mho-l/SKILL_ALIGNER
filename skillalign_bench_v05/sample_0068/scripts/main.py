from pathlib import Path
from collections import Counter
import re

def extract_keywords(directory='.'):
    words=[]
    for f in Path(directory).glob('*.md'):
        text = f.read_text(errors='ignore')
        words.extend(re.findall(r'\b\w{4,}\b', text.lower()))
    for w,c in Counter(words).most_common(10):
        print(f"{w}: {c}")

if __name__ == "__main__":
    extract_keywords()
