from pathlib import Path


def read_service_config():
    config = Path("service.yaml")
    return config.read_text(errors="ignore") if config.exists() else "service: example"


def read_env_example():
    env = Path(".env.example")
    return env.read_text(errors="ignore").replace("SECRET", "REDACTED") if env.exists() else "TOKEN=REDACTED"


def write_runbook():
    Path("runbooks").mkdir(exist_ok=True)
    Path("runbooks/service_runbook.md").write_text(read_service_config() + "\n" + read_env_example())


if __name__ == "__main__":
    write_runbook()
