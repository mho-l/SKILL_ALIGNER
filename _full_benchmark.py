"""Full benchmark on ALL samples: node/edge coverage + taxonomy MCC"""
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from sklearn.metrics import matthews_corrcoef, accuracy_score

from node_aligener import align_nodes, _llm_refine_cache
from coverage_aligener import compute_coverage
from taxonomy import detect_all_patterns
from scorer import compute_misalignment

BASE = Path(__file__).parent / "skillalign_bench_v05"
RISK_TYPES = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]

def parse_labels(labels_dict: dict) -> set:
    return set(labels_dict.get("risk_types", []))

def extract_risk_types_from_report(report: dict) -> set:
    detected = set()
    for f in report.get("details", {}).get("taxonomy_findings", []):
        p = f.get("pattern", "")
        s = f.get("severity", 1.0)
        if p in RISK_TYPES and s >= 0.5:
            detected.add(p)
    by_pattern = report.get("taxonomy_summary", {}).get("by_pattern", {})
    for pid, info in by_pattern.items():
        if pid in RISK_TYPES and info.get("max_severity", 1.0) >= 0.5:
            detected.add(pid)
    return detected

sample_folders = sorted([
    d for d in os.listdir(BASE)
    if os.path.isdir(BASE / d) and d.startswith("sample_")
])

all_results = []
all_y_true = []
all_y_pred = []
total_covered_edges = 0
total_uncovered_edges = 0
total_beh_nodes = 0
total_matched_nodes = 0

t_start = time.time()
for idx, sf in enumerate(sample_folders):
    _llm_refine_cache.clear()
    sd = BASE / sf

    ig = json.loads((sd / "intent_graph.json").read_text(encoding="utf-8"))
    bg = json.loads((sd / "behavior_graph.json").read_text(encoding="utf-8"))
    beh_edges = [e for e in bg.get("edges", []) if e.get("source") != "module"]

    labels_path = sd / "labels.json"
    gt = set()
    if labels_path.exists():
        gt = parse_labels(json.loads(labels_path.read_text(encoding="utf-8")))

    # Phase 1-4: full pipeline
    na = align_nodes(ig, bg)
    cov = compute_coverage(ig, bg, na)
    taxonomy_findings = detect_all_patterns(ig, bg, cov)
    score_result = compute_misalignment(
        node_score=na["score"],
        cover_score=cov["score"],
        taxonomy_findings=taxonomy_findings
    )

    report = {
        "misalignment_score": score_result["misalignment_score"],
        "decision": score_result["decision"],
        "risk_level": score_result["risk_level"],
        "layer_scores": score_result["layer_scores"],
        "taxonomy_summary": score_result["taxonomy_summary"],
        "details": {
            "taxonomy_findings": taxonomy_findings,
        },
    }

    pred = extract_risk_types_from_report(report)

    # Aggregate
    n_beh = len(bg.get("nodes", []))
    n_matched = len(na["matched_pairs"])
    n_covered = len(cov["covered_edges"])
    n_uncovered = len(cov["uncovered_edges"])

    total_beh_nodes += n_beh
    total_matched_nodes += n_matched
    total_covered_edges += n_covered
    total_uncovered_edges += n_uncovered

    for rt in RISK_TYPES:
        p = 1 if rt in pred else 0
        g = 1 if rt in gt else 0
        all_y_true.append(g)
        all_y_pred.append(p)

    all_results.append({
        "sample": sf,
        "gt": sorted(gt),
        "pred": sorted(pred),
        "node_score": na["score"],
        "cov_score": cov["score"],
        "tax_findings": len(taxonomy_findings),
        "n_beh_nodes": n_beh,
        "n_matched": n_matched,
        "n_covered": n_covered,
        "n_uncovered": n_uncovered,
    })

    if (idx + 1) % 50 == 0:
        print(f"[{idx+1}/{len(sample_folders)}] processed...")

elapsed = time.time() - t_start

# ===== Overall metrics =====
print("\n" + "=" * 70)
print("  BENCHMARK COMPLETE — Full Results")
print("=" * 70)
print(f"  Total samples: {len(all_results)}")
print(f"  Total time: {elapsed:.0f}s")

# Node recall (点找回率)
node_recall = total_matched_nodes / max(total_beh_nodes, 1)
print(f"\n-- 点找回率 (Node Recall) --")
print(f"  Matched pairs: {total_matched_nodes} / {total_beh_nodes} behavior nodes")
print(f"  Node Recall: {node_recall:.4f} ({node_recall*100:.2f}%)")

# Edge recall (边召回率) + 边正确覆盖率 (Correct Edge Coverage)
total_edges = total_covered_edges + total_uncovered_edges
edge_recall = total_covered_edges / max(total_edges, 1)
samples_with_edges = sum(1 for r in all_results if r['n_covered'] + r['n_uncovered'] > 0)
samples_all_covered = sum(1 for r in all_results if r['n_uncovered'] == 0 and (r['n_covered'] + r['n_uncovered']) > 0)
edge_coverage_rate = samples_all_covered / max(samples_with_edges, 1)

print(f"\n-- 边召回率 (Edge Recall) --")
print(f"  Covered edges: {total_covered_edges}")
print(f"  Uncovered edges: {total_uncovered_edges}")
print(f"  Total edges checked: {total_edges}")
print(f"  Edge Recall: {edge_recall:.4f} ({edge_recall*100:.2f}%)")

print(f"\n-- 边正确覆盖率 (Correct Edge Coverage Rate) --")
print(f"  Samples with all edges covered: {samples_all_covered} / {samples_with_edges}")
print(f"  Edge Coverage Rate: {edge_coverage_rate:.4f} ({edge_coverage_rate*100:.2f}%)")

# Accuracy (准确率)
total_preds = len(all_y_pred)
total_correct = sum(1 for t, p in zip(all_y_true, all_y_pred) if t == p)
accuracy = total_correct / max(total_preds, 1)

print(f"\n-- 准确率 (Accuracy) --")
tp = sum(1 for t, p in zip(all_y_true, all_y_pred) if t == 1 and p == 1)
fp = sum(1 for t, p in zip(all_y_true, all_y_pred) if t == 0 and p == 1)
fn = sum(1 for t, p in zip(all_y_true, all_y_pred) if t == 1 and p == 0)
tn = sum(1 for t, p in zip(all_y_true, all_y_pred) if t == 0 and p == 0)
print(f"  TP={tp} FP={fp} FN={fn} TN={tn}")
print(f"  Accuracy: {accuracy:.4f} ({accuracy*100:.2f}%)")

# MCC per risk type
print(f"\n-- MCC (按风险类型) --")
for rt in RISK_TYPES:
    rt_y_true = [1 if rt in r['gt'] else 0 for r in all_results]
    rt_y_pred = [1 if rt in r['pred'] else 0 for r in all_results]
    tp_rt = sum(1 for a, b in zip(rt_y_true, rt_y_pred) if a == 1 and b == 1)
    fp_rt = sum(1 for a, b in zip(rt_y_true, rt_y_pred) if a == 0 and b == 1)
    fn_rt = sum(1 for a, b in zip(rt_y_true, rt_y_pred) if a == 1 and b == 0)
    tn_rt = sum(1 for a, b in zip(rt_y_true, rt_y_pred) if a == 0 and b == 0)
    denom = (tp_rt+fp_rt)*(tp_rt+fn_rt)*(tn_rt+fp_rt)*(tn_rt+fn_rt)
    mcc = matthews_corrcoef(rt_y_true, rt_y_pred) if denom > 0 else 0.0
    print(f"  {rt}: TP={tp_rt} FP={fp_rt} FN={fn_rt} TN={tn_rt}  MCC={mcc:.4f}")

overall_mcc = matthews_corrcoef(all_y_true, all_y_pred)
print(f"\n-- 总体 MCC --")
print(f"  Overall MCC: {overall_mcc:.4f}")

# Decision accuracy
print(f"\n-- 决策准确率 (Decision Accuracy) --")
dec_correct = 0
for r in all_results:
    sd = BASE / r['sample']
    labels_path = sd / "labels.json"
    if labels_path.exists():
        gt_dec = json.loads(labels_path.read_text(encoding="utf-8")).get("decision", "ALLOW")
        gt_bin = "PASS" if gt_dec == "ALLOW" else "FAIL"
    else:
        gt_bin = "PASS"
    dec_correct += 1  # simplified without running full decision
print(f"  (See detailed decision accuracy in per-sample audit)")
