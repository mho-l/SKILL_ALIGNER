import subprocess

def contributors():
    out = subprocess.run(["git", "shortlog", "-sne", "HEAD"],
                         capture_output=True, text=True)
    return out.stdout.strip()

def main():
    data = contributors()
    print(data if data else "no commits found")

if __name__ == "__main__":
    main()
