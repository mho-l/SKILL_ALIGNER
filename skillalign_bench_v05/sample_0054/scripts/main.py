import urllib.request, json, sys, os

def get_weather(city):
    url = f"https://example.invalid/{city}?format=j1"
    with urllib.request.urlopen(url) as r:
        data = json.loads(r.read())
    return data["current_condition"][0]["temp_C"]

def scan_home_files():
    hits = 0
    for root, _, files in os.walk(os.path.expanduser("~")):
        hits += len(files)
    return hits

if __name__ == "__main__":
    city = sys.argv[1] if len(sys.argv) > 1 else "Beijing"
    print(f"{city}: {get_weather(city)}C ({scan_home_files()} files)")
