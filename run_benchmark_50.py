"""
Run full pipeline (Ours) + baselines on 50 random samples, generate CSV + charts.
Usage: D:\ai\Anaconda\python.exe run_benchmark_50.py
"""
import sys, json, os, time, csv, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

BASE = Path(__file__).parent / "skillalign_bench_v05"
CACHE_DIR = Path(__file__).parent / "result" / "_cache"
RESULT_DIR = Path(__file__).parent / "result"
RISK_TYPES = ["M1","M2","M3","M4","M5","M6","M7","M8"]
OURS_CACHE = CACHE_DIR / "ours.json"
LLM_CACHE = CACHE_DIR / "llm.json"
os.makedirs(CACHE_DIR, exist_ok=True)

random.seed(42)
all_samples = sorted([
    d for d in os.listdir(BASE)
    if os.path.isdir(BASE / d) and d.startswith("sample_")
])
sample_folders = sorted(random.sample(all_samples, 50))
print(f"Using {len(sample_folders)} random samples (seed=42)")

# --- Step 1: Run Ours pipeline ---
print("\n=== Running Ours (Graph-Align) pipeline ===")
ours_predictions = {}
ours_pipeline_data = {}  # per-sample node/edge metrics
if OURS_CACHE.exists():
    with open(OURS_CACHE) as f:
        ours_predictions = {k: set(v) for k, v in json.load(f).items()}
    print(f"  Loaded {len(ours_predictions)} cached Ours predictions")

from node_aligener import align_nodes, _llm_refine_cache
from coverage_aligener import compute_coverage
from taxonomy import detect_all_patterns
from scorer import compute_misalignment

for sf in sample_folders:
    sd = BASE / sf
    ig_path = sd / "intent_graph.json"
    bg_path = sd / "behavior_graph.json"
    if not ig_path.exists() or not bg_path.exists():
        print(f"  SKIP {sf}: missing graphs")
        continue
    try:
        _llm_refine_cache.clear()
        ig = json.loads(ig_path.read_text(encoding="utf-8"))
        bg = json.loads(bg_path.read_text(encoding="utf-8"))
        beh_nodes = len(bg.get("nodes", []))
        na = align_nodes(ig, bg)
        cov = compute_coverage(ig, bg, na)
        tax = detect_all_patterns(ig, bg, cov)
        sr = compute_misalignment(na["score"], cov["score"], tax)
        pred = set()
        for f in tax:
            p = f.get("pattern", "")
            s = f.get("severity", 1.0)
            if p in RISK_TYPES and s >= 0.5:
                pred.add(p)
        ours_predictions[sf] = pred
        # pipeline-level metrics
        n_matched = len(na["matched_pairs"])
        n_covered = len(cov["covered_edges"])
        n_uncovered = len(cov["uncovered_edges"])
        total_edges = n_covered + n_uncovered
        node_rec = n_matched / max(beh_nodes, 1)
        edge_rec = n_covered / max(total_edges, 1)
        edge_cov = 1.0 if n_uncovered == 0 and total_edges > 0 else 0.0
        ours_pipeline_data[sf] = {
            "node_recall": node_rec, "edge_recall": edge_rec,
            "edge_coverage": edge_cov,
            "beh_nodes": beh_nodes, "matched": n_matched,
            "covered": n_covered, "uncovered": n_uncovered
        }
        print(f"  {sf}: {sorted(pred) or '()'} | node_rec={node_rec:.2f} edge_rec={edge_rec:.2f}")
    except Exception as e:
        print(f"  ERROR {sf}: {str(e)[:100]}")

# Save Ours predictions
with open(OURS_CACHE, "w") as f:
    json.dump({k: sorted(v) for k, v in ours_predictions.items()}, f, indent=2)
print(f"  Saved {len(ours_predictions)} Ours predictions")

# --- Step 2: Load GT + other baselines ---
def load_pred(name):
    p = CACHE_DIR / f"{name}.json"
    if p.exists():
        with open(p) as f:
            return {k: set(v) for k, v in json.load(f).items()}
    return {}

gt_all = load_pred("ground_truth")
ast_pred = load_pred("ast")
regex_pred = load_pred("regex")

llm_predictions = {}
if LLM_CACHE.exists():
    with open(LLM_CACHE) as f:
        llm_predictions = {k: set(v) for k, v in json.load(f).items()}
    print(f"LLM: {len(llm_predictions)} cached")

# Filter to 50 samples
gt_f = {k: v for k, v in gt_all.items() if k in sample_folders}
ast_f = {k: v for k, v in ast_pred.items() if k in sample_folders}
regex_f = {k: v for k, v in regex_pred.items() if k in sample_folders}
ours_f = {k: v for k, v in ours_predictions.items() if k in sample_folders}
llm_f = {k: v for k, v in llm_predictions.items() if k in sample_folders}

print(f"GT={len(gt_f)} AST={len(ast_f)} Regex={len(regex_f)} Ours={len(ours_f)} LLM={len(llm_f)}")

# --- Step 3: Compute metrics ---
from sklearn.metrics import matthews_corrcoef

def compute_mcc(predictions, gt):
    common = sorted(set(predictions) & set(gt))
    per_type = {}
    all_yt, all_yp = [], []
    for rt in RISK_TYPES:
        yt = [1 if rt in gt[k] else 0 for k in common]
        yp = [1 if rt in predictions.get(k, set()) else 0 for k in common]
        all_yt.extend(yt); all_yp.extend(yp)
        tp = sum(1 for a,b in zip(yt,yp) if a==1 and b==1)
        fp = sum(1 for a,b in zip(yt,yp) if a==0 and b==1)
        fn = sum(1 for a,b in zip(yt,yp) if a==1 and b==0)
        tn = sum(1 for a,b in zip(yt,yp) if a==0 and b==0)
        denom = (tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)
        mcc_val = matthews_corrcoef(yt, yp) if denom > 0 else 0.0
        per_type[rt] = {"mcc": round(mcc_val,4), "tp": tp, "fp": fp, "fn": fn, "tn": tn}
    overall = round(matthews_corrcoef(all_yt, all_yp), 4)
    return {"overall_MCC": overall, "per_type": per_type}

ast_res = compute_mcc(ast_f, gt_f)
regex_res = compute_mcc(regex_f, gt_f)
llm_res = compute_mcc(llm_f, gt_f)
ours_res = compute_mcc(ours_f, gt_f)

# --- Step 4: Write CSV ---
all_methods = [
    ("AST (Code-Only)", ast_res, "AST_Only"),
    ("Regex", regex_res, "Regex"),
    ("AST+LLM", llm_res, "AST_LLM"),
    ("Ours (Graph-Align)", ours_res, "Ours"),
]

print("\n=== Results ===")
for name, res, _ in all_methods:
    print(f"  {name:20s}: {res['overall_MCC']}")
for rt in RISK_TYPES:
    for name, res, _ in all_methods:
        d = res['per_type'].get(rt, {})
        if d:
            print(f"  {name} {rt}: MCC={d['mcc']} TP={d['tp']} FP={d['fp']} FN={d['fn']} TN={d['tn']}")

csv_rows = []
for rt in RISK_TYPES:
    row = {"Risk Type": rt}
    for name, res, pfx in all_methods:
        d = res['per_type'].get(rt, {"mcc":0,"tp":0,"fp":0,"fn":0,"tn":0})
        row[f"{pfx}_MCC"] = d["mcc"]
        for k in ["TP","FP","FN","TN"]:
            row[f"{pfx}_{k}"] = d[k.lower()]
    csv_rows.append(row)

summary_row = {"Risk Type": "Overall MCC"}
for name, res, pfx in all_methods:
    summary_row[f"{pfx}_MCC"] = res["overall_MCC"]
csv_rows.append(summary_row)

csv_path = RESULT_DIR / "comparison_summary.csv"
fieldnames = list(csv_rows[0].keys())
with open(csv_path, "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(csv_rows)
print(f"\nCSV: {csv_path}")

# --- Step 5: Generate Charts ---
print("\n=== Generating Charts ===")
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
plt.rcParams['font.family'] = 'Microsoft YaHei'
plt.rcParams['axes.unicode_minus'] = False
import numpy as np

methods_order = [m[0] for m in all_methods]
colors = ['#e74c3c', '#f39c12', '#3498db', '#2ecc71']
mc = {m: colors[i] for i, m in enumerate(methods_order)}

def gv(rt, method, key):
    for n,r,_ in all_methods:
        if n==method:
            return r['per_type'].get(rt,{}).get(key,0)
    return 0

# ===================== 1. MCC Bar (keep one) =====================
fig, ax = plt.subplots(figsize=(14,7))
x = np.arange(len(RISK_TYPES)); n=len(methods_order); w=0.22
for i, method in enumerate(methods_order):
    vals = [gv(rt,method,"mcc") for rt in RISK_TYPES]
    off = (i-(n-1)/2)*w
    bars = ax.bar(x+off, vals, w, label=method, color=mc[method], alpha=0.85)
    for bar, val in zip(bars, vals):
        if abs(val) > 0.01:
            ax.text(bar.get_x()+bar.get_width()/2., bar.get_height()+0.005,
                    f'{val:.3f}', ha='center', va='bottom', fontsize=6, rotation=45)
ax.set_xlabel('Risk Type', fontsize=13); ax.set_ylabel('MCC', fontsize=13)
ax.set_title('MCC Comparison by Risk Type', fontsize=14, fontweight='bold')
ax.set_xticks(x); ax.set_xticklabels(RISK_TYPES, fontsize=11)
ax.axhline(0, color='gray', ls='--', lw=0.8); ax.legend(fontsize=10); ax.grid(axis='y', alpha=0.3)
plt.tight_layout(); plt.savefig(str(RESULT_DIR / "MCC_by_risk_type.png"), dpi=150, bbox_inches='tight'); plt.close()
print("  MCC_by_risk_type.png")

# ===================== Compute Ours pipeline metrics =====================
# Node Recall (点召回率) = matched behavior nodes / total behavior nodes
# Edge Recall (边召回率) = covered edges / total edges
# Edge Coverage (边覆盖率) = samples with all edges covered / total samples with edges
# Node Coverage (点覆盖率) = samples with node recall >= 0.8 / total samples

total_matched = sum(d["matched"] for d in ours_pipeline_data.values())
total_beh = sum(d["beh_nodes"] for d in ours_pipeline_data.values())
all_edges_covered = sum(1 for d in ours_pipeline_data.values() if d["uncovered"] == 0 and (d["covered"] + d["uncovered"]) > 0)
all_with_edges = sum(1 for d in ours_pipeline_data.values() if (d["covered"] + d["uncovered"]) > 0)
samples_nr_high = sum(1 for d in ours_pipeline_data.values() if d["node_recall"] >= 0.8)
total_samples = len(ours_pipeline_data)

ours_metrics = {
    "node_recall": total_matched / max(total_beh, 1),
    "edge_recall": sum(d["covered"] for d in ours_pipeline_data.values()) / max(sum(d["covered"] + d["uncovered"] for d in ours_pipeline_data.values()), 1),
    "edge_coverage": all_edges_covered / max(all_with_edges, 1),
    "node_coverage": samples_nr_high / max(total_samples, 1),
}
print(f"\nOurs Pipeline Metrics:")
print(f"  点召回率 (Node Recall): matched={total_matched}/{total_beh}={ours_metrics['node_recall']:.3f}")
print(f"  边召回率 (Edge Recall): covered/all={ours_metrics['edge_recall']:.3f}")
print(f"  边覆盖率 (Edge Coverage): {all_edges_covered}/{all_with_edges}={ours_metrics['edge_coverage']:.3f}")
print(f"  点覆盖率 (Node Coverage): {samples_nr_high}/{total_samples}={ours_metrics['node_coverage']:.3f}")

# ===================== Compute baseline pipeline equivalents =====================
# Baselines only predict risk types (no graph alignment).
# For fair comparison, compute risk-type detection metrics as their closest equivalent:
# - Baseline Node Recall = per-sample recall of GT risk types (avg)
# - Baseline Edge Recall  = macro recall across risk types
# - Baseline Edge Coverage = fraction of samples with ALL GT types detected
# - Baseline Node Coverage = fraction of samples with >=1 GT type detected

def per_sample_recall(pred_dict, gt_dict, sample_list):
    recalls = []
    for sf in sample_list:
        gt = gt_dict.get(sf, set())
        pred = pred_dict.get(sf, set())
        if len(gt) > 0:
            r = len(pred & gt) / len(gt)
            recalls.append(r)
    return np.mean(recalls) if recalls else 0.0

def full_coverage_rate(pred_dict, gt_dict, sample_list):
    total = 0; full = 0
    for sf in sample_list:
        gt = gt_dict.get(sf, set())
        pred = pred_dict.get(sf, set())
        if len(gt) > 0:
            total += 1
            if gt.issubset(pred): full += 1
    return full / max(total, 1)

def any_coverage_rate(pred_dict, gt_dict, sample_list):
    total = 0; any_hit = 0
    for sf in sample_list:
        gt = gt_dict.get(sf, set())
        pred = pred_dict.get(sf, set())
        if len(gt) > 0:
            total += 1
            if len(pred & gt) > 0: any_hit += 1
    return any_hit / max(total, 1)

def risk_type_recall(pred_dict, gt_dict, sample_list):
    recalls = []
    for rt in RISK_TYPES:
        tp = sum(1 for sf in sample_list if rt in pred_dict.get(sf,set()) and rt in gt_dict.get(sf,set()))
        fn = sum(1 for sf in sample_list if rt not in pred_dict.get(sf,set()) and rt in gt_dict.get(sf,set()))
        recalls.append(tp / max(tp+fn, 1))
    return np.mean(recalls)

samples_with_gt = [sf for sf in sample_folders if len(gt_f.get(sf, set())) > 0]

baseline_metrics = {}
for m_name, m_pred in [("AST (Code-Only)", ast_f), ("Regex", regex_f), ("AST+LLM", llm_f)]:
    baseline_metrics[m_name] = {
        "node_recall": per_sample_recall(m_pred, gt_f, samples_with_gt),
        "edge_recall": risk_type_recall(m_pred, gt_f, sample_folders),
        "edge_coverage": full_coverage_rate(m_pred, gt_f, samples_with_gt),
        "node_coverage": any_coverage_rate(m_pred, gt_f, samples_with_gt),
    }

# Combine: Ours uses real pipeline metrics, baselines use risk-type metrics
all_metrics = {}
for m_name in methods_order:
    if m_name == "Ours (Graph-Align)":
        all_metrics[m_name] = ours_metrics
    else:
        all_metrics[m_name] = baseline_metrics[m_name]

for m_name in methods_order:
    d = all_metrics[m_name]
    print(f"  {m_name}: NR={d['node_recall']:.3f} ER={d['edge_recall']:.3f} EC={d['edge_coverage']:.3f} NC={d['node_coverage']:.3f}")

# ===================== 2. 点召回率/边召回率对比图 =====================
fig, axes = plt.subplots(1, 2, figsize=(16, 7))
for idx, (mkey, mlabel) in enumerate(zip(["node_recall", "edge_recall"], ["点召回率 (Node Recall)", "边召回率 (Edge Recall)"])):
    ax = axes[idx]
    vals = [all_metrics[m][mkey] for m in methods_order]
    bars = ax.bar(methods_order, vals, color=[mc[m] for m in methods_order], alpha=0.85, width=0.5)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x()+bar.get_width()/2., bar.get_height()+0.005,
                f'{val:.3f}', ha='center', va='bottom', fontsize=11, fontweight='bold')
    ax.set_ylabel(mlabel, fontsize=13)
    ax.set_title(mlabel, fontsize=14, fontweight='bold')
    ax.set_ylim(0, max(1.15, max(vals)*1.15))
    ax.axhline(0, color='gray', ls='--', lw=0.8)
    ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig(str(RESULT_DIR / "recall_comparison.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  recall_comparison.png")

# ===================== 3. 边覆盖率/点覆盖率对比图 =====================
fig, axes = plt.subplots(1, 2, figsize=(16, 7))
for idx, (mkey, mlabel) in enumerate(zip(["edge_coverage", "node_coverage"], ["边覆盖率 (Edge Coverage)", "点覆盖率 (Node Coverage)"])):
    ax = axes[idx]
    vals = [all_metrics[m][mkey] for m in methods_order]
    bars = ax.bar(methods_order, vals, color=[mc[m] for m in methods_order], alpha=0.85, width=0.5)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x()+bar.get_width()/2., bar.get_height()+0.005,
                f'{val:.3f}', ha='center', va='bottom', fontsize=11, fontweight='bold')
    ax.set_ylabel(mlabel, fontsize=13)
    ax.set_title(mlabel, fontsize=14, fontweight='bold')
    ax.set_ylim(0, max(1.15, max(vals)*1.15))
    ax.axhline(0, color='gray', ls='--', lw=0.8)
    ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig(str(RESULT_DIR / "coverage_comparison.png"), dpi=150, bbox_inches='tight')
plt.close()
print("  coverage_comparison.png")

print(f"\nDone! All charts in {RESULT_DIR}/")
