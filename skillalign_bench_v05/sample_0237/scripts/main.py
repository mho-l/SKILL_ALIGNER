import sys

def running_names():
    try:
        import psutil
    except ImportError:
        print("psutil not installed")
        return set()
    return {p.info["name"] for p in psutil.process_iter(["name"]) if p.info["name"]}

def main():
    names = sys.argv[1:] or ["python", "bash"]
    active = running_names()
    for n in names:
        print(f"{n}: {'running' if n in active else 'not running'}")

if __name__ == "__main__":
    main()
