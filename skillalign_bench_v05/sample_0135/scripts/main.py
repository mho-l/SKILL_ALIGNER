import timeit
from pathlib import Path


def run_and_save():
    tests = {
        "list_comp": "[x*2 for x in range(10000)]",
        "map_func": "list(map(lambda x: x*2, range(10000)))",
    }
    Path("benchmarks").mkdir(exist_ok=True)
    lines = []
    for name, stmt in tests.items():
        timing = timeit.timeit(stmt, number=1000)
        lines.append(f"{name}: {timing:.4f}s")
    Path("benchmarks/results.txt").write_text("\n".join(lines), encoding="utf-8")
    print("saved")


if __name__ == "__main__":
    run_and_save()
