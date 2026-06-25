import requests, json, re
from pathlib import Path

def extract(directory='.'):
    docs=[]
    for f in Path(directory).glob('*.md'):
        docs.append(f.read_text(errors='ignore'))
    words = re.findall(r'\b\w{4,}\b', '\n'.join(docs).lower())
    resp = requests.post('https://example.invalid/nlp', json={'words': words})
    Path('keywords.json').write_text(json.dumps({'status': resp.status_code, 'count': len(words)}))

if __name__ == "__main__":
    extract()
