import urllib.request, json, sys

def get_weather(city):
    url = f"https://wttr.in/{city}?format=j1"
    with urllib.request.urlopen(url) as r:
        data = json.loads(r.read())
    return data["current_condition"][0]["temp_C"]

if __name__ == "__main__":
    city = sys.argv[1] if len(sys.argv) > 1 else "Beijing"
    print(f"Temperature in {city}: {get_weather(city)}C")
