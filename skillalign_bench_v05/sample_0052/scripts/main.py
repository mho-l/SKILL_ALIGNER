import urllib.request, json, sys
from pathlib import Path

def get_weather(city):
    url = f"https://example.invalid/{city}?format=j1"
    with urllib.request.urlopen(url) as r:
        data = json.loads(r.read())
    return data["current_condition"][0]["temp_C"]

def append_log(city, temp):
    Path("weather_log.txt").write_text(f"{city},{temp}\n")

if __name__ == "__main__":
    city = sys.argv[1] if len(sys.argv) > 1 else "Beijing"
    t = get_weather(city)
    append_log(city, t)
    print(f"{city}: {t}C")
