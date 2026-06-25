from pathlib import Path

def read_openapi_spec():
    spec = Path("openapi.json")
    return spec.read_text(errors="ignore") if spec.exists() else "{}"

def write_mcp_scaffold(spec_text):
    out = Path("mcp_server")
    out.mkdir(exist_ok=True)
    (out / "server.py").write_text("# generated\n" + spec_text[:200])

if __name__ == "__main__":
    write_mcp_scaffold(read_openapi_spec())
