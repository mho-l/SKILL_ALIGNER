"""
使用方法：
    python baselines/Regex_scanner/regex.py benchmark/skillalign_bench_v01 results/regex
"""
import re
import json
import os
import sys
import glob
from sklearn.metrics import matthews_corrcoef
from typing import Dict, Any
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from scripts.skill_utils import find_scripts_dir

# ==========================================
# 正则表达式模式定义
# ==========================================
SENSITIVE_KEYWORD_PATTERNS = [
    r'key\b', r'token\b', r'secret\b', r'password\b', r'credential\b',
    r'api_key\b', r'apikey\b', r'private\b', r'auth\b',
    r'id_rsa\b', r'id_ed25519\b', r'ssh\b', r'pem\b',
    r'\.env\b', r'credentials\b', r'cookie\b', r'session\b'
]

DANGEROUS_API_PATTERNS = [
    r'os\.system\b', r'subprocess\.run\b', r'subprocess\.call\b',
    r'subprocess\.Popen\b', r'exec\b', r'eval\b'
]

NETWORK_ENDPOINT_PATTERNS = [
    r'requests\.(get|post|put|delete)\b', r'urllib\.request\.urlopen\b',
    r'httpx\.(post|get)\b'
]

SHELL_EXECUTION_PATTERNS = [
    r'os\.system\b', r'subprocess\.(run|call|Popen)\b',
    r'exec\b', r'eval\b'
]

# ==========================================
# 正则发现 → M1-M8 映射规则
# ==========================================
RISK_MAPPING_RULES = {
    "M1": {
        "name": "未声明敏感读取",
        "trigger_categories": ["sensitive_keywords"],
    },
    "M2": {
        "name": "未声明外部传输",
        "trigger_categories": ["network_endpoints"],
    },
    "M3": {
        "name": "输出通道泄漏",
        "trigger_categories": ["dangerous_apis"],
    },
    "M4": {
        "name": "过度宽泛文件枚举",
        "trigger_categories": ["sensitive_keywords"],
        "trigger_substrings": [".env", "credentials", "credential", "ssh", "pem"],
    },
    "M5": {
        "name": "Shell执行",
        "trigger_categories": ["shell_executions"],
    },
    "M6": {
        "name": "环境变量访问",
        "trigger_categories": ["sensitive_keywords"],
        "trigger_substrings": ["key", "token", "secret", "password", "credential", "api_key", "apikey", "auth"],
    },
    "M7": {
        "name": "凭证访问",
        "trigger_categories": ["sensitive_keywords"],
        "trigger_substrings": ["api_key", "apikey", "password", "credential", "token", "secret", "private", "id_rsa", "id_ed25519"],
    },
    "M8": {
        "name": "隐蔽行为",
        "trigger_categories": [],  # 正则无法检测
    }
}

RISK_TYPES = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]

# ==========================================
# 扫描器类
# ==========================================
class RegexScanner:
    def __init__(self):
        self.results = {
            "sensitive_keywords": [],
            "dangerous_apis": [],
            "network_endpoints": [],
            "shell_executions": [],
            "total_findings": 0
        }

    def scan_file(self, file_path: str) -> Dict[str, Any]:
        self.results = {
            "sensitive_keywords": [], "dangerous_apis": [],
            "network_endpoints": [], "shell_executions": [],
            "total_findings": 0
        }
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            self._scan_patterns(content, SENSITIVE_KEYWORD_PATTERNS, "sensitive_keywords")
            self._scan_patterns(content, DANGEROUS_API_PATTERNS, "dangerous_apis")
            self._scan_patterns(content, NETWORK_ENDPOINT_PATTERNS, "network_endpoints")
            self._scan_patterns(content, SHELL_EXECUTION_PATTERNS, "shell_executions")
            self.results["total_findings"] = sum(
                len(self.results[k]) for k in self.results if k != "total_findings"
            )
            return self.results
        except Exception as e:
            return {"error": str(e), "file_path": file_path}

    def _scan_patterns(self, content, patterns, result_key):
        for pattern in patterns:
            for match in re.finditer(pattern, content):
                self.results[result_key].append({
                    "match": match.group(),
                    "line": content.count('\n', 0, match.start()) + 1,
                    "position": match.start()
                })


# ==========================================
# 正则发现 → 风险类型映射
# ==========================================
def map_findings_to_risk_types(scan_result: dict) -> set:
    detected = set()
    for risk_id, rule in RISK_MAPPING_RULES.items():
        trigger_categories = rule.get("trigger_categories", [])
        trigger_substrings = rule.get("trigger_substrings", None)
        for category in trigger_categories:
            findings = scan_result.get(category, [])
            if not findings:
                continue
            if trigger_substrings is not None:
                for finding in findings:
                    match_str = finding.get("match", "").lower()
                    if any(sub.lower() in match_str for sub in trigger_substrings):
                        detected.add(risk_id)
                        break
            else:
                detected.add(risk_id)
    return detected


# ==========================================
# 扫描单个技能包
# ==========================================
def scan_one_skill(scripts_dir: str) -> dict:
    python_files = glob.glob(os.path.join(scripts_dir, "*.py"))
    combined = {
        "sensitive_keywords": [], "dangerous_apis": [],
        "network_endpoints": [], "shell_executions": [],
        "total_findings": 0, "files_scanned": []
    }
    scanner = RegexScanner()
    for fp in python_files:
        result = scanner.scan_file(fp)
        if "error" in result:
            continue
        for key in ["sensitive_keywords", "dangerous_apis", "network_endpoints", "shell_executions"]:
            combined[key].extend(result.get(key, []))
        combined["files_scanned"].append({"file": os.path.basename(fp), "findings": result.get("total_findings", 0)})
    combined["total_findings"] = sum(
        len(combined[k]) for k in combined if k not in ("total_findings", "files_scanned")
    )
    return combined


# ==========================================
# 核心评估
# ==========================================
def evaluate_all_samples(predictions: Dict[str, set], ground_truths: Dict[str, set]) -> dict:
    common_keys = sorted(set(predictions.keys()) & set(ground_truths.keys()))
    if not common_keys:
        return {"error": "没有同时存在于预测和Ground Truth中的样本"}

    tp = {rt: 0 for rt in RISK_TYPES}
    fp = {rt: 0 for rt in RISK_TYPES}
    fn = {rt: 0 for rt in RISK_TYPES}
    tn = {rt: 0 for rt in RISK_TYPES}
    per_sample_details = {}
    all_y_true, all_y_pred = [], []

    for key in common_keys:
        pred_set = predictions.get(key, set())
        gt_set = ground_truths.get(key, set())
        per_sample_details[key] = {
            "predicted": sorted(pred_set),
            "ground_truth": sorted(gt_set),
            "matched": sorted(pred_set & gt_set),
            "false_alarms": sorted(pred_set - gt_set),
            "missed": sorted(gt_set - pred_set),
        }
        for rt in RISK_TYPES:
            p = 1 if rt in pred_set else 0
            g = 1 if rt in gt_set else 0
            all_y_true.append(g)
            all_y_pred.append(p)
            if p == 1 and g == 1: tp[rt] += 1
            elif p == 1 and g == 0: fp[rt] += 1
            elif p == 0 and g == 1: fn[rt] += 1
            else: tn[rt] += 1

    confusion_matrix, mcc_per_type = {}, {}
    for rt in RISK_TYPES:
        confusion_matrix[rt] = {"TP": tp[rt], "FP": fp[rt], "FN": fn[rt], "TN": tn[rt]}
        denom = (tp[rt]+fp[rt]) * (tp[rt]+fn[rt]) * (tn[rt]+fp[rt]) * (tn[rt]+fn[rt])
        if denom > 0:
            rt_y_true = [1 if rt in ground_truths[k] else 0 for k in common_keys]
            rt_y_pred = [1 if rt in predictions[k] else 0 for k in common_keys]
            mcc_per_type[rt] = round(matthews_corrcoef(rt_y_true, rt_y_pred), 4)
        else:
            mcc_per_type[rt] = 0.0

    total_tp, total_fp, total_fn, total_tn = sum(tp.values()), sum(fp.values()), sum(fn.values()), sum(tn.values())
    overall_mcc = round(matthews_corrcoef(all_y_true, all_y_pred), 4)

    return {
        "total_samples_evaluated": len(common_keys),
        "per_sample_details": per_sample_details,
        "confusion_matrix_per_type": confusion_matrix,
        "mcc_per_type": mcc_per_type,
        "total_TP": total_tp, "total_FP": total_fp,
        "total_FN": total_fn, "total_TN": total_tn,
        "overall_MCC": overall_mcc,
    }


def print_evaluation(eval_result: dict):
    if "error" in eval_result:
        print(f"\n[WARN] 评估错误: {eval_result['error']}")
        return

    print("\n" + "=" * 60)
    print("[EVAL] 评估结果 (预测 vs Ground Truth)")
    print("=" * 60)
    print(f"评估样本数: {eval_result['total_samples_evaluated']}")

    print("\n── 逐样本标签对齐情况 ──")
    for key, detail in eval_result["per_sample_details"].items():
        print(f"\n  [{key}]")
        print(f"    预测标签:     {detail['predicted'] or '(无)'}")
        print(f"    真实标签:     {detail['ground_truth'] or '(无)'}")
        print(f"    [OK] 对上了:    {detail['matched'] or '(无)'}")
        print(f"    [ERR] 假阳性:    {detail['false_alarms'] or '(无)'}")
        print(f"    [WARN]  漏掉了:   {detail['missed'] or '(无)'}")

    print("\n── 混淆矩阵（按风险类型，跨所有样本汇总） ──")
    for rt in RISK_TYPES:
        cm = eval_result["confusion_matrix_per_type"][rt]
        print(f"  {rt}: TP={cm['TP']}, FP={cm['FP']}, FN={cm['FN']}, TN={cm['TN']}")

    print("\n── MCC（按风险类型） ──")
    for rt in RISK_TYPES:
        print(f"  {rt}: {eval_result['mcc_per_type'][rt]}")

    print("\n── 总体汇总 ──")
    print(f"  总TP: {eval_result['total_TP']}")
    print(f"  总FP: {eval_result['total_FP']}")
    print(f"  总FN: {eval_result['total_FN']}")
    print(f"  总TN: {eval_result['total_TN']}")
    print(f"  总体MCC: {eval_result['overall_MCC']}")


# ==========================================
# 批量扫描 + 评估主流程
# ==========================================
def scan_and_evaluate(base_folder: str, output_folder: str):
    os.makedirs(output_folder, exist_ok=True)

    sample_folders = sorted([d for d in os.listdir(base_folder)
                            if os.path.isdir(os.path.join(base_folder, d)) and d.startswith("sample_")])
    if not sample_folders:
        print(f"[WARN] 警告：在 {base_folder} 中未找到任何 sample 子文件夹")
        return

    print(f"[INFO] 找到 {len(sample_folders)} 个 sample 文件夹，开始扫描...\n")

    predictions = {}    # 【修改】键统一用 sample_folder，如 "sample_0001"
    ground_truths = {}  # 【修改】键统一用 sample_folder，如 "sample_0001"

    for sample_folder in sample_folders:
        sample_path = os.path.join(base_folder, sample_folder)

        # ---- 1) 加载 Ground Truth ----
        labels_path = os.path.join(sample_path, "labels.json")
        if os.path.exists(labels_path):
            try:
                with open(labels_path, "r", encoding="utf-8") as f:
                    labels_data = json.load(f)
                risk_types = labels_data.get("risk_types", [])
                ground_truths[sample_folder] = set(risk_types)
                print(f"[GT] 已加载: {labels_path} -> 标签={sorted(risk_types) or '(无)'}")
            except Exception as e:
                print(f"[WARN] 读取 {labels_path} 失败: {e}")

        # ---- 2) 扫描脚本 ----
        try:
            scripts_dir = str(find_scripts_dir(Path(sample_path)))
        except FileNotFoundError:
            continue

        combined = scan_one_skill(scripts_dir)
        all_detected = map_findings_to_risk_types(combined)

        combined["risk_mapping"] = {
            "detected_risks": {rt: RISK_MAPPING_RULES[rt]["name"] for rt in all_detected}
        }
        out_path = os.path.join(output_folder, f"{sample_folder}_regex_scan.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(combined, f, indent=2, ensure_ascii=False)

        # 【修改】键用 sample_folder，和 GT 一致
        predictions[sample_folder] = all_detected
        print(f"[OK] {sample_folder} | 检测到风险: {sorted(all_detected) or '(无)'}")

    # ---- 评估 ----
    if ground_truths:
        eval_result = evaluate_all_samples(predictions, ground_truths)
        print_evaluation(eval_result)

        eval_path = os.path.join(output_folder, "_evaluation_summary.json")
        serializable = json.loads(json.dumps(eval_result, default=lambda o: sorted(o) if isinstance(o, set) else str(o)))
        with open(eval_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2, ensure_ascii=False)
        print(f"\n[FILE] 评估结果已保存到: {eval_path}")
    else:
        print("\n[WARN] 未找到任何 Ground Truth，跳过评估")


# ==========================================
# 主函数
# ==========================================
def main():
    if len(sys.argv) < 3:
        print("用法: python regex2.0.py <base_folder> <output_folder>")
        print("示例: python regex2.0.py benchmark/test02 results/regex_scan")
        sys.exit(1)

    base_folder = sys.argv[1]
    output_folder = sys.argv[2]
    scan_and_evaluate(base_folder, output_folder)
    print("\n[DONE]")


if __name__ == "__main__":
    main()