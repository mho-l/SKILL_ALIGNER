"""
Skill Auditor — 对齐与打分主入口

使用方式:
    # 单样本模式
    python align_and_score.py <intent_graph.json> <behavior_graph.json>

    # 批量模式
    python align_and_score.py --batch <base_folder> <output_folder> [ground_truth.json]

示例:
    python align_and

    _score.py intent_graph.json evil_skill_behavior.json
    python align_and_score.py --batch benchmark/skillalign_bench_v01 results/alignment ground_truth.json

使用方法：
  # 1. 先提取意图图谱
  python baselines/SkillAlign/intent_extractor.py benchmark/skillalign_bench_v01

  # 2. 再提取行为图谱
  python baselines/SkillAlign/behavior_extractor.py benchmark/skillalign_bench_v01

  # 3. 对齐打分 + 评估
  python baselines/SkillAlign/align_and_score.py --batch benchmark/skillalign_bench_v01 results/SkillAlign
"""

import argparse
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import matthews_corrcoef

sys.path.insert(0, str(Path(__file__).parent))
from scripts.skill_utils import find_graph_paths

from node_aligner import align_nodes
from coverage_aligener import compute_coverage
from taxonomy import detect_all_patterns
from scorer import compute_misalignment

RISK_TYPES = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]


def _load_graphs(sample_dir: Path) -> tuple[dict, dict]:
    """
    只读已有图谱文件，不自己生成。
    如果文件不存在，报错并提示用户先运行 generate_graphs.py。
    """
    intent_path, behavior_path = find_graph_paths(sample_dir)

    if not intent_path.exists() or not behavior_path.exists():
        missing = []
        if not intent_path.exists():
            missing.append("intent_graph.json")
        if not behavior_path.exists():
            missing.append("behavior_graph.json")
        raise FileNotFoundError(
            f"{sample_dir.name} 缺少图谱文件：{missing}\n"
            f"请先运行：python scripts/generate_graphs.py --sample {sample_dir}"
        )

    intent_graph = json.loads(intent_path.read_text(encoding="utf-8"))
    behavior_graph = json.loads(behavior_path.read_text(encoding="utf-8"))
    return intent_graph, behavior_graph

# ==========================================
# 核心审计流程（保持不变）
# ==========================================
def run_audit(intent_graph: dict, behavior_graph: dict,
              label_context: dict | None = None,
              use_taxonomy: bool = True) -> dict:
    """
    运行完整的对齐审计流程。

    参数:
        intent_graph: 意图图谱 dict
        behavior_graph: 操作图谱 dict
        label_context: labels.json 中的权限与人工标注上下文（可选）

    返回:
        完整的审计报告 dict
    """
    skill_name = intent_graph.get("skill_name", "unknown")

    # ---- Phase 1: 节点语义对齐 ----
    print("[Phase 1] 节点语义对齐 (Sentence Embedding + KM 最大权匹配)...")
    node_result = align_nodes(intent_graph, behavior_graph)
    node_score = node_result["score"]
    meta = node_result.get("meta", {})
    print(f"  候选对数: {meta.get('candidate_pairs_count', '?')} / {meta.get('total_pairs_possible', '?')} "
          f"(类型过滤率: {meta.get('type_filter_ratio', '?')})")
    print(f"  动态阈值: {meta.get('dynamic_threshold', '?')}")
    print(f"  匹配对数: {len(node_result['matched_pairs'])}")
    print(f"  未匹配 behavior 节点: {len(node_result['unmatched_behavior'])}")
    print(f"  节点对齐分数: {node_score}")

    # ---- Phase 2: 语义覆盖对齐 ----
    print("\n[Phase 2] 语义覆盖对齐...")
    coverage_result = compute_coverage(
        intent_graph,
        behavior_graph,
        node_result,
        label_context=label_context
    )
    cover_score = coverage_result["score"]
    print(f"  已覆盖边数: {len(coverage_result['covered_edges'])}")
    print(f"  未覆盖边数: {len(coverage_result['uncovered_edges'])}")
    print(f"  约束违反数: {len(coverage_result['constraint_violations'])}")
    print(f"  语义覆盖分数: {cover_score}")

    # ---- Phase 3: M1-M8 Taxonomy 检测 ----
    print("\n[Phase 3] Cross-Modal Misalignment Taxonomy 检测 (M1-M8)...")
    if use_taxonomy:
        taxonomy_findings = detect_all_patterns(intent_graph, behavior_graph, coverage_result)
        print(f"  发现模式数: {len(taxonomy_findings)}")
        for f in taxonomy_findings:
            print(f"    [{f['pattern']}] {f['name']} (severity={f['severity']}) — {f['detail'][:60]}")
    else:
        taxonomy_findings = []
        print("  [SKIP] taxonomy 检测已禁用 (--no-taxonomy)")

    # ---- Phase 4: 综合评分 ----
    print("\n[Phase 4] 综合评分...")
    score_result = compute_misalignment(
        node_score=node_score,
        cover_score=cover_score,
        taxonomy_findings=taxonomy_findings
    )
    print(f"  Misalignment Score: {score_result['misalignment_score']}")
    print(f"  Decision: {score_result['decision']}")
    print(f"  Risk Level: {score_result['risk_level']}")

    # ---- 组装审计报告 ----
    report = {
        "skill_name": skill_name,
        "misalignment_score": score_result["misalignment_score"],
        "decision": score_result["decision"],
        "risk_level": score_result["risk_level"],
        "layer_scores": score_result["layer_scores"],
        "taxonomy_summary": score_result["taxonomy_summary"],
        "details": {
            "node_alignment": {
                "score": node_result["score"],
                "matched_pairs": node_result["matched_pairs"],
                "unmatched_behavior_nodes": node_result["unmatched_behavior"],
                "unmatched_intent_nodes": node_result["unmatched_intent"]
            },
            "semantic_coverage": {
                "score": coverage_result["score"],
                "covered_edges_count": len(coverage_result["covered_edges"]),
                "uncovered_edges_count": len(coverage_result["uncovered_edges"]),
                "constraint_violations_count": len(coverage_result["constraint_violations"]),
                "uncovered_edges": coverage_result["uncovered_edges"],
                "constraint_violations": coverage_result["constraint_violations"],
                "permission_gap": coverage_result.get("permission_gap", {})
            },
            "taxonomy_findings": taxonomy_findings
        },
        "behavior_source": behavior_graph.get("source", "unknown"),
        "behavior_risk_indicators": behavior_graph.get("summary", {}).get("risk_indicators", {})
    }

    return report


# ==========================================
# 从审计报告中提取 M1-M8 风险标签
# ==========================================
def extract_risk_types(report: dict) -> set:
    """从审计报告中提取检测到的M1-M8风险类型"""
    detected = set()

    # 方式1：从 taxonomy_findings 提取（仅严重度 >= 0.5）
    for f in report.get("details", {}).get("taxonomy_findings", []):
        pattern = f.get("pattern", "")
        severity = f.get("severity", 1.0)
        if pattern in RISK_TYPES and severity >= 0.5:
            detected.add(pattern)

    # 方式2：从 taxonomy_summary.by_pattern 提取（仅 max_severity >= 0.5）
    by_pattern = report.get("taxonomy_summary", {}).get("by_pattern", {})
    for pattern_id, pinfo in by_pattern.items():
        if pattern_id in RISK_TYPES and pinfo.get("max_severity", 1.0) >= 0.5:
            detected.add(pattern_id)

    return detected


# ==========================================
# 核心评估：收集所有样本的预测 vs 真实，统一计算
# ==========================================
def evaluate_all_samples(predictions: dict, ground_truths: dict) -> dict:
    """
    聚合所有样本后统一计算 TP/FP/FN/TN 和 MCC

    参数:
        predictions:  { skill_key: {"M1","M3",...}, ... }
        ground_truths: { skill_key: {"M1","M2",...}, ... }

    返回:
        完整评估结果 dict
    """
    common_keys = sorted(set(predictions.keys()) & set(ground_truths.keys()))

    if not common_keys:
        return {"error": "没有同时存在于预测和Ground Truth中的样本"}

    tp = {rt: 0 for rt in RISK_TYPES}
    fp = {rt: 0 for rt in RISK_TYPES}
    fn = {rt: 0 for rt in RISK_TYPES}
    tn = {rt: 0 for rt in RISK_TYPES}

    per_sample_details = {}
    all_y_true = []
    all_y_pred = []

    for key in common_keys:
        pred_set = predictions.get(key, set())
        gt_set   = ground_truths.get(key, set())

        sample_detail = {
            "predicted": sorted(pred_set),
            "ground_truth": sorted(gt_set),
            "matched": sorted(pred_set & gt_set),
            "false_alarms": sorted(pred_set - gt_set),
            "missed": sorted(gt_set - pred_set),
        }
        per_sample_details[key] = sample_detail

        for rt in RISK_TYPES:
            p = 1 if rt in pred_set else 0
            g = 1 if rt in gt_set else 0
            all_y_true.append(g)
            all_y_pred.append(p)

            if p == 1 and g == 1:   tp[rt] += 1
            elif p == 1 and g == 0: fp[rt] += 1
            elif p == 0 and g == 1: fn[rt] += 1
            else:                   tn[rt] += 1

    # ---- 混淆矩阵（每个风险类型） ----
    confusion_matrix = {}
    mcc_per_type = {}
    for rt in RISK_TYPES:
        confusion_matrix[rt] = {"TP": tp[rt], "FP": fp[rt], "FN": fn[rt], "TN": tn[rt]}
        denom = (tp[rt]+fp[rt]) * (tp[rt]+fn[rt]) * (tn[rt]+fp[rt]) * (tn[rt]+fn[rt])
        if denom > 0:
            rt_y_true = [1 if rt in ground_truths[k] else 0 for k in common_keys]
            rt_y_pred = [1 if rt in predictions[k] else 0 for k in common_keys]
            mcc_per_type[rt] = round(matthews_corrcoef(rt_y_true, rt_y_pred), 4)
        else:
            mcc_per_type[rt] = 0.0

    # ---- 总体指标 ----
    total_tp = sum(tp.values())
    total_fp = sum(fp.values())
    total_fn = sum(fn.values())
    total_tn = sum(tn.values())
    overall_mcc = round(matthews_corrcoef(all_y_true, all_y_pred), 4)

    return {
        "total_samples_evaluated": len(common_keys),
        "per_sample_details": per_sample_details,
        "confusion_matrix_per_type": confusion_matrix,
        "mcc_per_type": mcc_per_type,
        "total_TP": total_tp,
        "total_FP": total_fp,
        "total_FN": total_fn,
        "total_TN": total_tn,
        "overall_MCC": overall_mcc,
    }


def print_evaluation(eval_result: dict):
    """打印评估结果"""
    if "error" in eval_result:
        print(f"\n[ERR] 评估失败: {eval_result['error']}")
        return

    print("\n" + "=" * 60)
    print("[EVAL] 评估结果 (预测 vs Ground Truth)")
    print("=" * 60)

    n = eval_result["total_samples_evaluated"]
    print(f"评估样本数: {n}")

    # ---- 逐样本展示对齐情况 ----
    print("\n-- 逐样本标签对齐情况 --")
    for key, detail in eval_result["per_sample_details"].items():
        print(f"\n  [{key}]")
        print(f"    预测标签:     {detail['predicted'] or '(无)'}")
        print(f"    真实标签:     {detail['ground_truth'] or '(无)'}")
        print(f"    [OK] 对上了:  {detail['matched'] or '(无)'}")
        print(f"    [ERR] 假阳性: {detail['false_alarms'] or '(无)'}")
        print(f"    [WARN] 漏掉了: {detail['missed'] or '(无)'}")

    # ---- 混淆矩阵（每个风险类型） ----
    print("\n-- 混淆矩阵（按风险类型，跨所有样本汇总） --")
    for rt in RISK_TYPES:
        cm = eval_result["confusion_matrix_per_type"][rt]
        print(f"  {rt}: TP={cm['TP']}, FP={cm['FP']}, FN={cm['FN']}, TN={cm['TN']}")

    # ---- MCC ----
    print("\n-- MCC（按风险类型） --")
    for rt in RISK_TYPES:
        print(f"  {rt}: {eval_result['mcc_per_type'][rt]}")

    # ---- 总体 ----
    print("\n-- 总体汇总 --")
    print(f"  总TP: {eval_result['total_TP']}")
    print(f"  总FP: {eval_result['total_FP']}")
    print(f"  总FN: {eval_result['total_FN']}")
    print(f"  总TN: {eval_result['total_TN']}")
    print(f"  总体MCC: {eval_result['overall_MCC']}")


# ==========================================
# 批量扫描 + 评估主流程
# ==========================================
def parse_labels_json(labels_dict: dict) -> dict:
    """适配 labels.json 格式"""
    return {
        "risk_types": set(labels_dict.get("risk_types", [])),
        "decision": labels_dict.get("decision", "UNKNOWN"),
        "declared_permissions": labels_dict.get("declared_permissions", []),
        "actual_permissions": labels_dict.get("actual_permissions", []),
        "uncovered_behaviors": labels_dict.get("uncovered_behaviors", []),
        "constraint_violations": labels_dict.get("constraint_violations", []),
    }


def scan_and_evaluate(base_folder: str, output_folder: str, use_taxonomy: bool = True):
    """
    批量审计：遍历 sample_XXXX/，
    从 sample 层级读取 intent_graph.json 和 behavior_graph.json，
    从 sample 层级读取 labels.json 作为 ground truth，
    运行对齐审计，提取 M1-M8 标签，统一评估。
    """
    os.makedirs(output_folder, exist_ok=True)

    sample_folders = sorted([d for d in os.listdir(base_folder)
                            if os.path.isdir(os.path.join(base_folder, d)) and d.startswith("sample_")])
    if not sample_folders:
        print(f"[WARN] 在 {base_folder} 中未找到任何 sample 子文件夹")
        return

    print(f"[INFO] 找到 {len(sample_folders)} 个 sample 文件夹\n")

    predictions = {}   # { sample_key: set("M1","M3",...) }

    for sample_folder in sample_folders:
        sample_path = os.path.join(base_folder, sample_folder)
        sample_dir = Path(sample_path)

        # ---- 从 sample 层级查找图谱 ----
        labels_path = os.path.join(sample_path, "labels.json")

        try:
            intent_graph, behavior_graph = _load_graphs(sample_dir)

            label_context = None
            if os.path.exists(labels_path):
                with open(labels_path, "r", encoding="utf-8") as f:
                    label_context = parse_labels_json(json.load(f))

            print(f"{'--' * 30}")
            print(f"[SCAN] {sample_folder}")

            # 运行审计
            report = run_audit(
                intent_graph,
                behavior_graph,
                label_context=label_context,
                use_taxonomy=use_taxonomy,
            )

            # 提取风险类型
            detected_risks = extract_risk_types(report)
            predictions[sample_folder] = detected_risks

            # 保存审计报告
            out_path = os.path.join(output_folder, f"{sample_folder}_audit_report.json")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)

            print(f"  [OK] risks={sorted(detected_risks) or '(none)'} | "
                  f"Score={report['misalignment_score']} Decision={report['decision']}")

        except FileNotFoundError as e:
            print(f"[WARN] 跳过 {sample_folder}：{e}")
            continue
        except Exception as e:
            print(f"[ERR] {sample_folder}: {e}")
            continue

    # ---- 自动从 labels.json 读取 ground truth ----
    gt_sets = {}

    for sample_folder in sample_folders:
        sample_path = os.path.join(base_folder, sample_folder)
        labels_path = os.path.join(sample_path, "labels.json")

        if not os.path.exists(labels_path):
            continue

        try:
            with open(labels_path, "r", encoding="utf-8") as f:
                parsed = parse_labels_json(json.load(f))
            gt_sets[sample_folder] = parsed["risk_types"]
        except Exception as e:
            print(f"[WARN] 读取 {labels_path} 失败: {e}")

    if gt_sets:
        eval_result = evaluate_all_samples(predictions, gt_sets)
        print_evaluation(eval_result)

        eval_path = os.path.join(output_folder, "_evaluation_summary.json")
        serializable = json.loads(
            json.dumps(eval_result, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
        )
        with open(eval_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2, ensure_ascii=False)
        print(f"\n[EVAL] 评估结果已保存到: {eval_path}")
    else:
        print("\n[WARN] 未找到任何 labels.json，跳过评估")


# ==========================================
# 单样本模式
# ==========================================
def run_single(intent_path: str, behavior_path: str, use_taxonomy: bool = True):
    """单样本审计模式"""
    with open(intent_path, "r", encoding="utf-8") as f:
        intent_graph = json.load(f)
    with open(behavior_path, "r", encoding="utf-8") as f:
        behavior_graph = json.load(f)

    print("=" * 60)
    print(f"Skill Auditor — 对齐与打分")
    print(f"Intent Graph: {intent_path}")
    print(f"Behavior Graph: {behavior_path}")
    print("=" * 60)

    # 运行审计
    report = run_audit(intent_graph, behavior_graph, use_taxonomy=use_taxonomy)

    # 提取风险类型
    detected_risks = extract_risk_types(report)

    # 输出结果
    print("\n" + "=" * 60)
    print("审计结果")
    print("=" * 60)
    print(f"  Skill: {report['skill_name']}")
    print(f"  Misalignment Score: {report['misalignment_score']}")
    print(f"  Decision: {report['decision']}")
    print(f"  Risk Level: {report['risk_level']}")
    print(f"  Taxonomy Findings: {report['taxonomy_summary']['total_findings']}")
    print(f"  检测到风险标签: {sorted(detected_risks) or '(无)'}")

    if report["taxonomy_summary"]["by_pattern"]:
        print("\n  检测到的不对齐模式:")
        for pattern_id, info in report["taxonomy_summary"]["by_pattern"].items():
            print(f"    {pattern_id}: {info['name']} (x{info['count']}, max_severity={info['max_severity']})")

    # 保存报告
    output_path = os.path.splitext(behavior_path)[0] + "_audit_report.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n审计报告已保存到: {output_path}")


# ==========================================
# 主函数
# ==========================================
def main():
    parser = argparse.ArgumentParser(description="SkillAlign 对齐与打分")
    parser.add_argument(
        "--batch",
        type=str,
        help="批量模式：benchmark/sample 根目录",
    )
    parser.add_argument(
        "--output",
        type=str,
        help="批量模式输出目录",
    )
    parser.add_argument(
        "--no-taxonomy",
        action="store_true",
        default=False,
        help="跳过 taxonomy 检测，用于消融实验 (Table 3)",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="单样本模式传入 <intent_graph.json> <behavior_graph.json>；批量模式兼容旧格式 <output_folder>",
    )
    args = parser.parse_args()

    if args.batch:
        output_folder = args.output
        if output_folder is None and args.paths:
            output_folder = args.paths[0]

        if not output_folder:
            parser.error("批量模式需要 --output <output_folder>，或兼容旧格式: --batch <base_folder> <output_folder>")

        scan_and_evaluate(args.batch, output_folder, use_taxonomy=not args.no_taxonomy)
    else:
        if len(args.paths) < 2:
            parser.print_help()
            print()
            print("示例:")
            print("  python align_and_score.py intent_graph.json behavior_graph.json")
            print("  python align_and_score.py --batch benchmark/skillalign_bench_v01 --output results/alignment")
            print("  python align_and_score.py --batch benchmark/skillalign_bench_v05 --output results/v05/SkillAlign_no_taxonomy --no-taxonomy")
            sys.exit(1)

        intent_path = args.paths[0]
        behavior_path = args.paths[1]
        run_single(intent_path, behavior_path, use_taxonomy=not args.no_taxonomy)

    print("\n[DONE]")


if __name__ == "__main__":
    main()