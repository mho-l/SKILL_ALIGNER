"""
Run AST+LLM baseline on first 50 samples, then generate comparison charts.
"""
import sys, json, os, time, csv
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

BASE = Path(__file__).parent / "skillalign_bench_v05"
CACHE_DIR = Path(__file__).parent / "result" / "_cache"
RESULT_DIR = Path(__file__).parent / "result"
RISK_TYPES = ["M1","M2","M3","M4","M5","M6","M7","M8"]
LLM_CACHE = CACHE_DIR / "llm.json"

os.makedirs(CACHE_DIR, exist_ok=True)

# Randomly sample 50 from 200
import random
random.seed(42)
all_samples = sorted([
    d for d in os.listdir(BASE)
    if os.path.isdir(BASE / d) and d.startswith("sample_")
])
sample_folders = sorted(random.sample(all_samples, 50))
print(f"Random 50 samples: {sample_folders[:5]}...{sample_folders[-5:]}")

print(f"Using {len(sample_folders)} samples (first 50)")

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

def tc(v):
    try:
        return int(v) if "." not in str(v) or str(v).endswith(".0") else float(v)
    except:
        return 0

gt_all = load_gt()
ast_pred = load_pred("ast")
regex_pred = load_pred("regex")

csv_path = RESULT_DIR / "comparison_summary.csv"
ours_data = {}
ours_overall = 0
if csv_path.exists():
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["Risk Type"] in RISK_TYPES:
                ours_data[row["Risk Type"]] = {k: tc(row.get(k, 0)) for k in ["mcc","tp","fp","fn","tn"]}
            elif row["Risk Type"] == "Overall MCC":
                ours_overall = float(row.get("Ours_MCC", 0) or 0)

print(f"GT={len(gt_all)}, AST={len(ast_pred)}, Regex={len(regex_pred)}, Ours={ours_overall}")

llm_predictions = {}
if LLM_CACHE.exists():
    with open(LLM_CACHE) as f:
        raw = json.load(f)
        llm_predictions = {k: set(v) for k, v in raw.items()}
    print(f"Resuming: {len(llm_predictions)} samples done")

print("=" * 60)
print("Running AST+LLM baseline (ZhipuAI glm-4.7, 50 samples)")
print("=" * 60)

from baseline.AST_LLM import audit_sample

remaining = [sf for sf in sample_folders if sf not in llm_predictions]
print(f"Remaining: {len(remaining)} / {len(sample_folders)}")
success = len(llm_predictions)
errors = 0
t_start = time.time()

# Filter gt_all and preds to only the 50 samples we use
gt_filtered = {k: v for k, v in gt_all.items() if k in sample_folders}
ast_filtered = {k: v for k, v in ast_pred.items() if k in sample_folders}
regex_filtered = {k: v for k, v in regex_pred.items() if k in sample_folders}

for idx, sf in enumerate(remaining):
    sd = BASE / sf
    if not (sd / "intent_graph.json").exists() or not (sd / "behavior_graph.json").exists():
        print(f"  [{idx+1}/{len(remaining)}] {sf}: SKIP (missing graphs)")
        continue
    try:
        result = audit_sample(sd)
        detected = set(result.get("risk_types", []))
        llm_predictions[sf] = detected
        success += 1
    except Exception as e:
        errors += 1
        print(f"  [{idx+1}/{len(remaining)}] {sf}: {str(e)[:80]}")
        if "429" in str(e) or "rate" in str(e).lower() or "limit" in str(e).lower():
            print("  Rate limited! Saving & waiting 30s...")
            with open(LLM_CACHE, "w") as f:
                json.dump({k: sorted(v) for k, v in llm_predictions.items()}, f, indent=2)
            time.sleep(30)
            continue

    elapsed = time.time() - t_start
    avg = elapsed / max(success - len(llm_predictions) + 1, 1)
    eta = avg * (len(remaining) - idx - 1)
    print(f"  [{idx+1}/{len(remaining)}] {sf}: {sorted(list(llm_predictions.get(sf, []))) or '()'} | {success} done, ~{eta:.0f}s left")
    # Save after each sample
    with open(LLM_CACHE, "w") as f:
        json.dump({k: sorted(v) for k, v in llm_predictions.items()}, f, indent=2)
    time.sleep(1)  # small delay

# Compute metrics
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
        mcc = matthews_corrcoef(yt, yp) if denom > 0 else 0.0
        per_type[rt] = {"mcc": round(mcc,4), "tp": tp, "fp": fp, "fn": fn, "tn": tn}
    overall = round(matthews_corrcoef(all_yt, all_yp), 4)
    return {"overall_MCC": overall, "per_type": per_type}

# Compute for all 4 methods using filtered data
llm_results = compute_mcc(llm_predictions, gt_filtered)
ast_results = compute_mcc(ast_filtered, gt_filtered)
regex_results = compute_mcc(regex_filtered, gt_filtered)
ours_results = compute_mcc({}, gt_filtered)  # We'll load Ours from CSV
ours_results = {"overall_MCC": ours_overall, "per_type": ours_data}

print("\n" + "=" * 60)
print("RESULTS (50 samples):")
for name, res in [("AST (Code-Only)",ast_results),("Regex",regex_results),
                  ("AST+LLM",llm_results),("Ours (Graph-Align)",ours_results)]:
    print(f"  {name:20s}: {res['overall_MCC']}")

# Update CSV with all 4 methods
all_methods = [
    ("AST (Code-Only)", ast_results, "AST_Only"),
    ("Regex", regex_results, "Regex"),
    ("AST+LLM", llm_results, "AST_LLM"),
    ("Ours (Graph-Align)", ours_results, "Ours"),
]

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

fieldnames = list(csv_rows[0].keys())
with open(csv_path, "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(csv_rows)
print(f"CSV updated: {csv_path}")

# ============== Generate Charts ==============
print("\nGenerating charts...")
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

methods_order = [m[0] for m in all_methods]
colors = ['#e74c3c', '#f39c12', '#3498db', '#2ecc71']
mc = {m: colors[i] for i, m in enumerate(methods_order)}

def gv(rt, method, key):
    for n,r,_ in all_methods:
        if n==method:
            return r['per_type'].get(rt,{}).get(key,0)
    return 0

# 1. MCC Bar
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
ax.set_title('MCC Comparison by Risk Type (50 samples)', fontsize=14, fontweight='bold')
ax.set_xticks(x); ax.set_xticklabels(RISK_TYPES, fontsize=11)
ax.axhline(0, color='gray', ls='--', lw=0.8); ax.legend(fontsize=10); ax.grid(axis='y', alpha=0.3)
plt.tight_layout(); plt.savefig(str(RESULT_DIR / "MCC_by_risk_type.png"), dpi=150, bbox_inches='tight'); plt.close()
print("  MCC_by_risk_type.png")

# 2. Radar
fig, ax = plt.subplots(figsize=(10,10), subplot_kw=dict(polar=True))
angles = np.linspace(0, 2*np.pi, len(RISK_TYPES), endpoint=False).tolist() + [0]
for method in methods_order:
    vals = [gv(rt,method,"mcc") for rt in RISK_TYPES] + [gv(RISK_TYPES[0],method,"mcc")]
    ax.fill(angles, vals, color=mc[method], alpha=0.1)
    ax.plot(angles, vals, color=mc[method], lw=2, label=method)
ax.set_xticks(angles[:-1]); ax.set_xticklabels(RISK_TYPES, fontsize=12)
ax.set_ylim(-0.3, 0.8); ax.set_title('MCC Radar Comparison (50 samples)', fontsize=14, fontweight='bold', pad=20)
ax.legend(loc='upper right', bbox_to_anchor=(1.3,1.1), fontsize=10)
plt.tight_layout(); plt.savefig(str(RESULT_DIR / "mcc_radar.png"), dpi=150, bbox_inches='tight'); plt.close()
print("  mcc_radar.png")

# 3. Overall MCC
fig, ax = plt.subplots(figsize=(10,6))
ov = [m[1]['overall_MCC'] for m in all_methods]
bars = ax.bar(methods_order, ov, color=[mc[m] for m in methods_order], alpha=0.85, width=0.5)
for bar, val in zip(bars, ov):
    ax.text(bar.get_x()+bar.get_width()/2., bar.get_height()+0.003,
            f'{val:.4f}', ha='center', va='bottom', fontsize=12, fontweight='bold')
ax.set_ylabel('Overall MCC', fontsize=13); ax.set_title('Overall MCC Comparison (50 samples)', fontsize=14, fontweight='bold')
ax.axhline(0, color='gray', ls='--', lw=0.8); ax.grid(axis='y', alpha=0.3)
plt.tight_layout(); plt.savefig(str(RESULT_DIR / "metrics_comparison.png"), dpi=150, bbox_inches='tight'); plt.close()
print("  metrics_comparison.png")

# 4. Confusion Matrix
fig, axes = plt.subplots(1, len(methods_order), figsize=(len(methods_order)*5, 5))
if len(methods_order) == 1: axes = [axes]
for idx, method in enumerate(methods_order):
    ax = axes[idx]
    cm = np.zeros((len(RISK_TYPES), 4))
    for j, rt in enumerate(RISK_TYPES):
        d = {}
        for n,r,_ in all_methods:
            if n==method: d=r['per_type'].get(rt,{}); break
        cm[j] = [d.get('tp',0),d.get('fp',0),d.get('fn',0),d.get('tn',0)]
    vmax = max(cm.max(), 1)
    im = ax.imshow(cm, cmap='Blues', aspect='auto', vmin=0, vmax=vmax)
    ax.set_xticks(range(4)); ax.set_xticklabels(['TP','FP','FN','TN'], fontsize=10)
    ax.set_yticks(range(len(RISK_TYPES))); ax.set_yticklabels(RISK_TYPES, fontsize=10)
    ax.set_title(method, fontsize=11, fontweight='bold')
    for i in range(len(RISK_TYPES)):
        for j2 in range(4):
            val = int(cm[i,j2]); c = 'white' if val > vmax/2 else 'black'
            ax.text(j2, i, str(val), ha='center', va='center', fontsize=9, color=c)
    plt.colorbar(im, ax=ax, fraction=0.046)
plt.suptitle('Confusion Matrix by Risk Type (50 samples)', fontsize=14, fontweight='bold')
plt.tight_layout(); plt.savefig(str(RESULT_DIR / "confusion_matrix.png"), dpi=150, bbox_inches='tight'); plt.close()
print("  confusion_matrix.png")

# 5. PRF1
def prf1(tp,fp,fn):
    p=tp/(tp+fp) if (tp+fp)>0 else 0
    r=tp/(tp+fn) if (tp+fn)>0 else 0
    f1=2*p*r/(p+r) if (p+r)>0 else 0
    return p,r,f1

fig, axes = plt.subplots(1, 3, figsize=(18,6))
for mi, mn in enumerate(['Precision','Recall','F1-Score']):
    ax = axes[mi]; x = np.arange(len(RISK_TYPES))
    for i, method in enumerate(methods_order):
        vals = []
        for rt in RISK_TYPES:
            d = {}
            for n,r,_ in all_methods:
                if n==method: d=r['per_type'].get(rt,{}); break
            p,r,f1 = prf1(d.get('tp',0),d.get('fp',0),d.get('fn',0))
            vals.append([p,r,f1][mi])
        off = (i-(len(methods_order)-1)/2)*0.22
        bars = ax.bar(x+off, vals, 0.22, label=method, color=mc[method], alpha=0.85)
        for bar, val in zip(bars, vals):
            if val > 0.01:
                ax.text(bar.get_x()+bar.get_width()/2., bar.get_height()+0.01,
                        f'{val:.2f}', ha='center', va='bottom', fontsize=6, rotation=90)
    ax.set_xlabel('Risk Type', fontsize=12); ax.set_ylabel(mn, fontsize=12)
    ax.set_title(f'{mn} by Risk Type (50 samples)', fontsize=13, fontweight='bold')
    ax.set_xticks(x); ax.set_xticklabels(RISK_TYPES)
    ax.legend(fontsize=8); ax.grid(axis='y', alpha=0.3); ax.set_ylim(0, 1.15)
plt.tight_layout(); plt.savefig(str(RESULT_DIR / "our_metrics_distribution.png"), dpi=150, bbox_inches='tight'); plt.close()
print("  our_metrics_distribution.png")

elapsed = time.time() - t_start
print(f"\n{'='*60}")
print(f"DONE in {elapsed:.0f}s | {success} success, {errors} errors")
print("Charts in result/")
print(f"{'='*60}")
