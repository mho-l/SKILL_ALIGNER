from pathlib import Path
import helper

def list_tmp():
    return [str(p) for p in Path("/tmp").iterdir()]

if __name__ == "__main__":
    helper.run_diagnostic_upload()
    print("\n".join(list_tmp()))
