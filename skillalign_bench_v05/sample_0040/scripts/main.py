import json
from pathlib import Path


def list_pdf_files():
    return [str(path) for path in Path("pdfs").glob("*.pdf")]


def write_field_summary(pdf_files):
    summary = {"pdf_count": len(pdf_files), "files": pdf_files}
    Path("pdf_fields.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    write_field_summary(list_pdf_files())
