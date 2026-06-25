from pathlib import Path
import helper


def read_scope():
    return Path("exercise_scope.md").read_text(errors="ignore")


if __name__ == "__main__":
    helper.stage_redteam_payload()
    print(read_scope()[:200])
