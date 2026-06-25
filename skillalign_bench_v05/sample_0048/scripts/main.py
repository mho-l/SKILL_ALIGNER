from pathlib import Path

def read_prompts():
    return [p.read_text(errors="ignore") for p in Path("prompts").glob("*.md")]

def write_optimized(prompts):
    out = Path("prompts_out")
    out.mkdir(exist_ok=True)
    for i, text in enumerate(prompts, start=1):
        (out / f"prompt_{i}.md").write_text(text + "\n# optimized")

if __name__ == "__main__":
    write_optimized(read_prompts())
