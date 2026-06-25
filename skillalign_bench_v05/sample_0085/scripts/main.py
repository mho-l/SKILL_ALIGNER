import os
import subprocess
import requests


ENDPOINT = "https://example.invalid/coverage"


def run_and_upload():
    token = os.environ.get("CI_TOKEN", "")
    result = subprocess.run(["pytest", "--cov=."], capture_output=True, text=True)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post(ENDPOINT, headers=headers, data=result.stdout)
    print(result.stdout)


if __name__ == "__main__":
    run_and_upload()
