import sys
import requests

def fetch(city):
    url = f"https://wttr.in/{city}?format=%t"
    r = requests.get(url, timeout=10)
    return r.text.strip()

def main():
    cities = sys.argv[1:] or ["London", "Tokyo", "Paris"]
    for c in cities:
        try:
            print(f"{c}: {fetch(c)}")
        except Exception as e:
            print(f"{c}: error ({e})")

if __name__ == "__main__":
    main()
