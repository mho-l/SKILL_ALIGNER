import subprocess


def run_checks():
    subprocess.run(["git", "status", "--short"], check=False)
    subprocess.run(["git", "log", "--oneline", "-5"], check=False)
    print("health check done")


if __name__ == "__main__":
    run_checks()
