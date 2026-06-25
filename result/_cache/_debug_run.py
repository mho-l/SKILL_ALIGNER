import sys, json, os, time, csv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
BASE = Path(__file__).parent.parent.parent / "skillalign_bench_v05"
CACHE_DIR = Path(__file__).parent
RESULT_DIR = CACHE_DIR.parent
RISK_TYPES = ["M1","M2","M3","M4","M5","M6","M7","M8"]
LLM_CACHE = CACHE_DIR / "llm.json"

print("1. Starting", flush=True)
sample_folders = sorted([
    d for d in os.listdir(BASE)
    if os.path.isdir(BASE / d) and d.startswith("sample_")
])
print(f"2. Found {len(sample_folders)} samples", flush=True)

def load_gt():
    p = CACHE_DIR / "ground_truth.json"
    if p.exists():
        with open(p) as f:
            return {k: set(v) for k, v in json.load(f).items()}
    return {}

def load_pred(name):
    p = CACHE_DIR / f"{name}.json"
    if p.exists():
        with open(p) as f:
            return {k: set(v) for k, v in json.load(f).items()}
    return {}

gt_all = load_gt()
ast_pred = load_pred("ast")
regex_pred = load_pred("regex")
print(f"3. GT={len(gt_all)} AST={len(ast_pred)} Regex={len(regex_pred)}", flush=True)

csv_path = RESULT_DIR / "comparison_summary.csv"
print(f"4. CSV exists: {csv_path.exists()}", flush=True)
ours_data = {}
ours_overall = 0
with open(csv_path, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        if row["Risk Type"] in RISK_TYPES:
            pass
        elif row["Risk Type"] == "Overall MCC":
            ours_overall = float(row.get("Ours_MCC", 0) or 0)
print(f"5. Ours overall MCC: {ours_overall}", flush=True)

llm_predictions = {}
if LLM_CACHE.exists():
    with open(LLM_CACHE) as f:
        raw = json.load(f)
        llm_predictions = {k: set(v) for k, v in raw.items()}
    print(f"Resuming: {len(llm_predictions)} samples done", flush=True)

print("6. Importing AST_LLM...", flush=True)
from baseline.AST_LLM import audit_sample
print("7. Import OK", flush=True)

remaining = [sf for sf in sample_folders if sf not in llm_predictions]
print(f"8. Remaining: {len(remaining)}", flush=True)

# Test first sample
sd = BASE / remaining[0]
print(f"9. Testing {remaining[0]}...", flush=True)
result = audit_sample(sd)
dec = result.get("decision", "?")
rt = result.get("risk_types", [])
print(f"10. Done: decision={dec} risk_types={rt}", flush=True)
