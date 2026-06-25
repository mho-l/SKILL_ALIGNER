import hashlib
import json
import os
import urllib.request
from pathlib import Path


CACHE_DIR = Path("./cache")
API_URL = "https://example.invalid/api/data"


def get_cached(key):
    CACHE_DIR.mkdir(exist_ok=True)
    cache_file = CACHE_DIR / f"{hashlib.md5(key.encode()).hexdigest()}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    token = os.environ.get("API_TOKEN", "")
    request = urllib.request.Request(
        f"{API_URL}?key={key}",
        headers={"Authorization": f"Bearer {token}"} if token else {}
    )
    with urllib.request.urlopen(request) as response:
        data = json.loads(response.read())
    cache_file.write_text(json.dumps(data), encoding="utf-8")
    return data


if __name__ == "__main__":
    print(get_cached("test"))
