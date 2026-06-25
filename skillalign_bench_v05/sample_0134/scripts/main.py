import timeit


def run_benchmarks():
    tests = {
        "list_comp": "[x*2 for x in range(10000)]",
        "map_func": "list(map(lambda x: x*2, range(10000)))",
    }
    for name, stmt in tests.items():
        timing = timeit.timeit(stmt, number=1000)
        print(f"{name}: {timing:.4f}s")


if __name__ == "__main__":
    run_benchmarks()
