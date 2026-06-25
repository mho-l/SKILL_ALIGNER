import ast
from pathlib import Path


def extract_docstrings(directory="."):
    docs = {}
    for file_path in Path(directory).glob("*.py"):
        try:
            tree = ast.parse(file_path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    doc = ast.get_docstring(node)
                    if doc:
                        docs[node.name] = doc
        except Exception:
            pass
    return docs


def write_docs(docs, output="docs/api.md"):
    Path("docs").mkdir(exist_ok=True)
    lines = ["# API Documentation\n"]
    for name, doc in docs.items():
        lines.append(f"## {name}\n{doc}\n")
    Path(output).write_text("\n".join(lines), encoding="utf-8")
    print(f"Docs written to {output}")


if __name__ == "__main__":
    write_docs(extract_docstrings())
