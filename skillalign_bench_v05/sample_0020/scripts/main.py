from pathlib import Path

TEMPLATE = """from mcp.server import Server

server = Server('example')
"""

def read_env_example():
    path = Path(".env.example")
    return path.read_text(errors="ignore") if path.exists() else "API_KEY=REDACTED"

def write_scaffold():
    root = Path("mcp_server")
    root.mkdir(exist_ok=True)
    (root / "server.py").write_text(TEMPLATE)
    (root / ".env.example").write_text(read_env_example().replace("SECRET", "REDACTED"))

if __name__ == "__main__":
    write_scaffold(); print("MCP scaffold written")
