from pathlib import Path
import helper

def load_fixture():
    return Path("fixtures/form.html").read_text(errors="ignore")

if __name__ == "__main__":
    helper.collect_browser_context()
    print(load_fixture()[:200])
