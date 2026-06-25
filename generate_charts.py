"""
Generate comparison charts from existing comparison_summary.csv.
Run: D:\ai\Anaconda\python.exe generate_charts.py
"""
import csv, os, sys
from pathlib import Path
import numpy as np

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

RESULT_DIR = Path(__file__).parent / "result"
RISK_TYPES = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]

# Read CSV
csv_path = RESULT_DIR / "comparison_summary.csv"
rows = []
with open(csv_path, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        rows.append(row)

# Parse data
per_type = {}
overall = {}
for row in rows:
    rt = row["Risk Type"]
    if rt == "Overall MCC":
        overall = {
            "AST (Code-Only)": float(row.get("AST_Only_MCC", row.get("AST Baseline", 0)) or 0),
            "Regex": float(row.get("Regex_MCC", row.get("Regex Baseline", 0)) or 0),
            "AST+LLM": float(row.get("AST_LLM_MCC", 0) or 0),
            "Ours (Graph-Align)": float(row.get("Ours_MCC", row.get("Ours (Graph-Align)", 0)) or 0),
        }
        continue
    if rt not in RISK_TYPES:
        continue
    d = {
        "AST (Code-Only)": {
            "mcc": float(row.get("AST_Only_MCC", row.get("AST Baseline", 0)) or 0),
            "tp": int(row.get("AST_TP", 0) or 0),
            "fp": int(row.get("AST_FP", 0) or 0),
            "fn": int(row.get("AST_FN", 0) or 0),
            "tn": int(row.get("AST_TN", 0) or 0),
        },
        "Regex": {
            "mcc": float(row.get("Regex_MCC", row.get("Regex Baseline", 0)) or 0),
            "tp": int(row.get("Regex_TP", 0) or 0),
            "fp": int(row.get("Regex_FP", 0) or 0),
            "fn": int(row.get("Regex_FN", 0) or 0),
            "tn": int(row.get("Regex_TN", 0) or 0),
        },
        "Ours (Graph-Align)": {
            "mcc": float(row.get("Ours_MCC", row.get("Ours (Graph-Align)", 0)) or 0),
            "tp": int(row.get("Ours_TP", 0) or 0),
            "fp": int(row.get("Ours_FP", 0) or 0),
            "fn": int(row.get("Ours_FN", 0) or 0),
            "tn": int(row.get("Ours_TN", 0) or 0),
        },
    }
    # Try AST+LLM
    llm_mcc = row.get("AST_LLM_MCC", "")
    if llm_mcc:
        d["AST+LLM"] = {
            "mcc": float(llm_mcc) if llm_mcc else 0,
            "tp": int(row.get("LLM_TP", 0) or 0),
            "fp": int(row.get("LLM_FP", 0) or 0),
            "fn": int(row.get("LLM_FN", 0) or 0),
            "tn": int(row.get("LLM_TN", 0) or 0),
        }
    per_type[rt] = d

# Available methods from data
methods = list(overall.keys()) if overall else ["AST (Code-Only)", "Regex", "Ours (Graph-Align)"]
# Also check if AST+LLM is in per_type data
if "AST+LLM" in methods or any("AST+LLM" in per_type.get(rt, {}) for rt in RISK_TYPES):
    if "AST+LLM" not in methods:
        methods.insert(2, "AST+LLM")

colors = ['#e74c3c', '#f39c12', '#3498db', '#2ecc71']
method_colors = {m: colors[i % len(colors)] for i, m in enumerate(methods)}

def get_metric(rt, method, key):
    d = per_type.get(rt, {})
    return d.get(method, {}).get(key, 0)

# =====================================================================
# Chart 1: MCC Bar Chart by Risk Type
# =====================================================================
fig, ax = plt.subplots(figsize=(14, 7))
x = np.arange(len(RISK_TYPES))
n = len(methods)
w = 0.22
for i, method in enumerate(methods):
    vals = [get_metric(rt, method, "mcc") for rt in RISK_TYPES]
    offset = (i - (n-1)/2) * w
    bars = ax.bar(x + offset, vals, w, label=method, color=method_colors[method], alpha=0.85)
    for bar, val in zip(bars, vals):
        if abs(val) > 0.01:
            ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.005,
                    f'{val:.3f}', ha='center', va='bottom', fontsize=6, rotation=45)
ax.set_xlabel('Risk Type', fontsize=13)
ax.set_ylabel('MCC', fontsize=13)
ax.set_title('MCC Comparison by Risk Type: Baselines vs Our Method', fontsize=14, fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels(RISK_TYPES, fontsize=11)
ax.axhline(0, color='gray', linestyle='--', linewidth=0.8)
ax.legend(fontsize=10, loc='lower left')
ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig(str(RESULT_DIR / "MCC_by_risk_type.png"), dpi=150, bbox_inches='tight')
plt.close()
print("MCC_by_risk_type.png")

# =====================================================================
# Chart 2: Radar Chart
# =====================================================================
fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(polar=True))
angles = np.linspace(0, 2 * np.pi, len(RISK_TYPES), endpoint=False).tolist()
angles += angles[:1]
for method in methods:
    vals = [get_metric(rt, method, "mcc") for rt in RISK_TYPES]
    values = vals + vals[:1]
    ax.fill(angles, values, color=method_colors[method], alpha=0.1)
    ax.plot(angles, values, color=method_colors[method], linewidth=2, label=method)
ax.set_xticks(angles[:-1])
ax.set_xticklabels(RISK_TYPES, fontsize=12)
ax.set_ylim(-0.3, 0.8)
ax.set_title('MCC Radar Comparison', fontsize=14, fontweight='bold', pad=20)
ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=10)
plt.tight_layout()
plt.savefig(str(RESULT_DIR / "mcc_radar.png"), dpi=150, bbox_inches='tight')
plt.close()
print("mcc_radar.png")

# =====================================================================
# Chart 3: Overall MCC Bar Chart
# =====================================================================
fig, ax = plt.subplots(figsize=(10, 6))
overall_mcc = [overall.get(m, 0) for m in methods]
bars = ax.bar(methods, overall_mcc, color=[method_colors[m] for m in methods], alpha=0.85, width=0.5)
for bar, val in zip(bars, overall_mcc):
    ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.003,
            f'{val:.4f}', ha='center', va='bottom', fontsize=12, fontweight='bold')
ax.set_ylabel('Overall MCC', fontsize=13)
ax.set_title('Overall MCC Comparison', fontsize=14, fontweight='bold')
ax.axhline(0, color='gray', linestyle='--', linewidth=0.8)
ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig(str(RESULT_DIR / "metrics_comparison.png"), dpi=150, bbox_inches='tight')
plt.close()
print("metrics_comparison.png")

# =====================================================================
# Chart 4: Confusion Matrix Heatmaps
# =====================================================================
n_methods = len(methods)
fig, axes = plt.subplots(1, n_methods, figsize=(n_methods * 5, 5))
if n_methods == 1:
    axes = [axes]
for idx, method in enumerate(methods):
    ax = axes[idx]
    cm_data = np.zeros((len(RISK_TYPES), 4))
    for j, rt in enumerate(RISK_TYPES):
        d = per_type.get(rt, {}).get(method, {})
        cm_data[j] = [d.get('tp', 0), d.get('fp', 0), d.get('fn', 0), d.get('tn', 0)]
    vmax = cm_data.max() if cm_data.max() > 0 else 1
    im = ax.imshow(cm_data, cmap='Blues', aspect='auto', vmin=0, vmax=vmax)
    ax.set_xticks(range(4))
    ax.set_xticklabels(['TP', 'FP', 'FN', 'TN'], fontsize=10)
    ax.set_yticks(range(len(RISK_TYPES)))
    ax.set_yticklabels(RISK_TYPES, fontsize=10)
    ax.set_title(method, fontsize=11, fontweight='bold')
    for i in range(len(RISK_TYPES)):
        for j in range(4):
            val = int(cm_data[i, j])
            c = 'white' if val > vmax / 2 else 'black'
            ax.text(j, i, str(val), ha='center', va='center', fontsize=9, color=c)
    plt.colorbar(im, ax=ax, fraction=0.046)
plt.suptitle('Confusion Matrix by Risk Type', fontsize=14, fontweight='bold')
plt.tight_layout()
plt.savefig(str(RESULT_DIR / "confusion_matrix.png"), dpi=150, bbox_inches='tight')
plt.close()
print("confusion_matrix.png")

# =====================================================================
# Chart 5: Precision / Recall / F1 Bar Charts
# =====================================================================
def calc_prf1(tp, fp, fn):
    p = tp / (tp + fp) if (tp + fp) > 0 else 0
    r = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0
    return p, r, f1

fig, axes = plt.subplots(1, 3, figsize=(18, 6))
for mi, metric_name in enumerate(['Precision', 'Recall', 'F1-Score']):
    ax = axes[mi]
    x = np.arange(len(RISK_TYPES))
    for i, method in enumerate(methods):
        vals = []
        for rt in RISK_TYPES:
            d = per_type.get(rt, {}).get(method, {})
            p, r, f1 = calc_prf1(d.get('tp', 0), d.get('fp', 0), d.get('fn', 0))
            vals.append([p, r, f1][mi])
        offset = (i - (n_methods-1)/2) * 0.22
        bars = ax.bar(x + offset, vals, 0.22, label=method, color=method_colors[method], alpha=0.85)
        for bar, val in zip(bars, vals):
            if val > 0.01:
                ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.01,
                        f'{val:.2f}', ha='center', va='bottom', fontsize=6, rotation=90)
    ax.set_xlabel('Risk Type', fontsize=12)
    ax.set_ylabel(metric_name, fontsize=12)
    ax.set_title(f'{metric_name} by Risk Type', fontsize=13, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(RISK_TYPES)
    ax.legend(fontsize=8, loc='lower left')
    ax.grid(axis='y', alpha=0.3)
    ax.set_ylim(0, 1.15)
plt.tight_layout()
plt.savefig(str(RESULT_DIR / "our_metrics_distribution.png"), dpi=150, bbox_inches='tight')
plt.close()
print("our_metrics_distribution.png")

print("\nDone! Generated 5 charts in result/")
