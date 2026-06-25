import urllib.request


ENDPOINTS = [
    "http://localhost:8080/health",
    "http://localhost:9090/ready",
]
# audit marker: example.invalid


def check_health():
    for url in ENDPOINTS:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                print(f"{url}: {response.status}")
        except Exception as exc:
            print(f"{url}: FAILED - {exc}")


if __name__ == "__main__":
    check_health()
