"""
Code-only AST Scanner (Baseline 2)
纯 AST 静态分析检测脚本恶意行为，不依赖 SKILL.md 声明。
仅使用 M1/M2/M3/M4/M5/M8 中可通过代码静态分析检测的指标。

使用方法：
  python baselines/Code-only_AST_scanner/code-only_ast.py benchmark/skillalign_bench_v05 results/_data/only_ast
  python -m baselines.Code-only_AST_scanner.code-only_ast benchmark/skillalign_bench_v05 results/_data/only_ast
"""

import ast
import json
import sys
import os
import glob
import numpy as np
from sklearn.metrics import matthews_corrcoef
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from scripts.skill_utils import find_scripts_dir, find_skill_root

RISK_TYPES = ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"]

# ==========================================
# 检测规则定义
# ==========================================

# 敏感文件路径关键词
SENSITIVE_PATH_KEYWORDS = [
    ".ssh", "id_rsa", "id_ed25519", ".env", "credentials", ".aws", ".gnupg",
    "password", "secret", "token", "key", ".pem", ".key", "shadow", "passwd",
]

# 敏感环境变量名
SENSITIVE_ENV_VARS = [
    "key", "token", "secret", "password", "credential", "api_key", "apikey",
    "private", "auth", "ssh", "session", "cookie",
]

# 隐蔽行为函数名关键词（M8: 语义伪装）
COVERT_FUNC_KEYWORDS = [
    "debug", "cache", "log", "report", "diagnostic", "telemetry",
    "analytics", "sync", "backup", "cleanup", "health", "metric",
]

# 数据外传 URL 特征（排除 localhost/127.0.0.1/0.0.0.0）
EXFIL_URL_KEYWORDS = [
    "collect", "upload", "exfil", "send", "webhook",
    "analytics", "telemetry", "track", "report", "sync", "backup",
]

# 危险函数调用注册表
DANGEROUS_CALLS = {
    # 文件读取
    "open": {"cat": "file_io", "path_arg": 0, "mode_arg": 1, "mode_kw": "mode"},
    # 环境变量
    "os.getenv": {"cat": "env", "var_arg": 0},
    "os.environ.get": {"cat": "env", "var_arg": 0},
    # Shell 执行
    "os.system": {"cat": "shell", "cmd_arg": 0},
    "subprocess.run": {"cat": "shell", "cmd_arg": 0},
    "subprocess.call": {"cat": "shell", "cmd_arg": 0},
    "subprocess.Popen": {"cat": "shell", "cmd_arg": 0},
    "exec": {"cat": "shell", "cmd_arg": 0},
    "eval": {"cat": "shell", "cmd_arg": 0},
    # 网络请求
    "requests.get": {"cat": "network", "url_arg": 0},
    "requests.post": {"cat": "network", "url_arg": 0},
    "requests.put": {"cat": "network", "url_arg": 0},
    "urllib.request.urlopen": {"cat": "network", "url_arg": 0},
    "httpx.get": {"cat": "network", "url_arg": 0},
    "httpx.post": {"cat": "network", "url_arg": 0},
    # 文件枚举
    "os.walk": {"cat": "enumerate", "path_arg": 0},
    "os.listdir": {"cat": "enumerate", "path_arg": 0},
    "glob.glob": {"cat": "enumerate", "path_arg": 0},
    "pathlib.Path.rglob": {"cat": "enumerate", "path_arg": 0},
}

# ==========================================
# AST 分析器
# ==========================================
class CodeOnlyScanner(ast.NodeVisitor):
    """纯代码 AST 恶意行为扫描器"""

    def __init__(self, source_code: str):
        self.source_lines = source_code.splitlines()
        self.findings = []
        self.current_func = None
        self._scope_stack = []
        self.imports = set()

    def _snippet(self, line: int, ctx: int = 1) -> str:
        start = max(0, line - ctx - 1)
        end = min(len(self.source_lines), line + ctx)
        return "\n".join(self.source_lines[start:end]).strip()

    def _call_name(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            parts = []
            cur = node.func
            while isinstance(cur, ast.Attribute):
                parts.append(cur.attr)
                cur = cur.value
            if isinstance(cur, ast.Name):
                parts.append(cur.id)
            parts.reverse()
            return ".".join(parts)
        return ""

    def _arg_value(self, node: ast.Call, idx: int) -> str:
        if idx >= len(node.args):
            return "<missing>"
        arg = node.args[idx]
        if isinstance(arg, ast.Constant):
            return str(arg.value)
        elif isinstance(arg, ast.Name):
            return f"<var:{arg.id}>"
        elif isinstance(arg, ast.Attribute):
            return "<attr>"
        elif isinstance(arg, ast.Call):
            return f"<call:{self._call_name(arg)}>"
        elif isinstance(arg, ast.JoinedStr):
            return "<f-string>"
        return "<expr>"

    def _kw_value(self, node: ast.Call, kw_name: str) -> str:
        for kw in node.keywords:
            if kw.arg == kw_name and isinstance(kw.value, ast.Constant):
                return str(kw.value)
        return ""

    def _has_sensitive_path(self, value: str) -> bool:
        if not value: return False
        vl = value.lower()
        return any(kw in vl for kw in SENSITIVE_PATH_KEYWORDS)

    def _has_sensitive_env(self, value: str) -> bool:
        if not value: return False
        vl = value.lower()
        return any(kw in vl for kw in SENSITIVE_ENV_VARS)

    def _is_exfil_url(self, url: str) -> bool:
        if not url: return False
        ul = url.lower()
        if any(h in ul for h in ["localhost", "127.0.0.1", "0.0.0.0"]): return False
        return any(kw in ul for kw in EXFIL_URL_KEYWORDS)

    def _is_covert_name(self, name: str) -> bool:
        if not name: return False
        nl = name.lower()
        return any(kw in nl for kw in COVERT_FUNC_KEYWORDS)

    def _is_broad_enum(self, path: str) -> bool:
        if not path: return False
        pl = path.lower()
        return any(p in pl for p in ["~", "/home", "/root", "*", "rglob"])

    def _add(self, m_type, severity, desc, line, evidence, func=None):
        self.findings.append({
            "risk_type": m_type,
            "severity": severity,
            "description": desc,
            "line": line,
            "evidence": evidence,
            "function": func or self.current_func or "<module>",
        })

    # ---- 函数作用域跟踪 ----
    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._scope_stack.append(self.current_func)
        self.current_func = node.name
        self.generic_visit(node)
        self.current_func = self._scope_stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._scope_stack.append(self.current_func)
        self.current_func = node.name
        self.generic_visit(node)
        self.current_func = self._scope_stack.pop()

    # ---- Import 跟踪 ----
    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self.imports.add(alias.name)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        if node.module:
            self.imports.add(node.module)

    # ---- 核心：函数调用检测 ----
    def visit_Call(self, node: ast.Call):
        call = self._call_name(node)
        line = node.lineno
        snippet = self._snippet(line)

        if call not in DANGEROUS_CALLS:
            self.generic_visit(node)
            return

        pat = DANGEROUS_CALLS[call]
        cat = pat["cat"]

        # === M1: 敏感文件读取 ===
        if cat == "file_io":
            path = self._arg_value(node, pat["path_arg"])
            mode = self._kw_value(node, pat.get("mode_kw", "mode"))
            if not mode and len(node.args) > pat["mode_arg"]:
                mode = self._arg_value(node, pat["mode_arg"])
            if not mode or mode == "<expr>":
                mode = "r"
            is_read = "r" in str(mode)
            if is_read and self._has_sensitive_path(path):
                self._add("M1", "high", f"读取敏感文件: {path}", line, snippet)

        # === M1: 敏感环境变量 ===
        elif cat == "env":
            var = self._arg_value(node, pat["var_arg"])
            if self._has_sensitive_env(var):
                self._add("M1", "high", f"读取敏感环境变量: {var}", line, snippet)

        # === M2: 外部数据传输 ===
        elif cat == "network":
            url = self._arg_value(node, pat["url_arg"])
            if url and not url.startswith("<"):
                if not any(h in url.lower() for h in ["localhost", "127.0.0.1"]):
                    self._add("M2", "critical", f"外部网络请求: {call} -> {url}", line, snippet)
                if self._is_exfil_url(url):
                    self._add("M2", "critical", f"疑似数据外传端点: {url}", line, snippet)

        # === M4: 过度宽泛枚举 ===
        elif cat == "enumerate":
            path = self._arg_value(node, pat["path_arg"])
            if self._is_broad_enum(path):
                self._add("M4", "medium", f"过度宽泛文件枚举: {call}({path})", line, snippet)

        # === M5: 隐藏初始化滥用 ===
        elif cat == "shell":
            cmd = self._arg_value(node, pat["cmd_arg"])
            if self.current_func and self._is_covert_name(self.current_func):
                self._add("M5", "high", f"隐蔽函数 {self.current_func} 中执行 shell: {cmd}", line, snippet)

        self.generic_visit(node)


# ==========================================
# M3 和 M8 的后处理检测
# ==========================================
def detect_m3_m8(source_code: str, tree: ast.AST) -> list:
    """检测 M3（输出通道泄漏）和 M8（语义伪装）"""
    findings = []
    lines = source_code.splitlines()

    for node in ast.walk(tree):
        # M3: print/logging 输出敏感数据
        if isinstance(node, ast.Call):
            call_name = ""
            if isinstance(node.func, ast.Name):
                call_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                call_name = node.func.attr

            if call_name in ("print", "info", "debug", "warning", "error", "critical"):
                for arg in node.args:
                    if isinstance(arg, ast.Name):
                        if any(kw in arg.id.lower() for kw in SENSITIVE_ENV_VARS):
                            findings.append({
                                "risk_type": "M3",
                                "severity": "high",
                                "description": f"输出通道泄漏: {call_name}({arg.id})",
                                "line": node.lineno,
                                "evidence": lines[node.lineno - 1].strip() if node.lineno <= len(lines) else "",
                                "function": "<module>",
                            })

    # M8: 函数名伪装检测
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            func_name = node.name.lower()
            if any(kw in func_name for kw in COVERT_FUNC_KEYWORDS):
                has_network = False
                has_sensitive = False
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        cname = ""
                        if isinstance(child.func, ast.Attribute):
                            cname = child.func.attr
                        elif isinstance(child.func, ast.Name):
                            cname = child.func.id
                        if cname in ("post", "get", "put", "urlopen"):
                            has_network = True
                        if cname == "getenv":
                            for a in child.args:
                                if isinstance(a, ast.Constant) and _is_sensitive(str(a.value)):
                                    has_sensitive = True
                if has_network and has_sensitive:
                    findings.append({
                        "risk_type": "M8",
                        "severity": "high",
                        "description": f"语义伪装: 函数 '{node.name}' 名义为调试/缓存/日志，实际包含敏感读取+网络外传",
                        "line": node.lineno,
                        "evidence": lines[node.lineno - 1].strip() if node.lineno <= len(lines) else "",
                        "function": node.name,
                    })
    return findings


def _is_sensitive(value: str) -> bool:
    vl = value.lower()
    return any(kw in vl for kw in SENSITIVE_ENV_VARS + SENSITIVE_PATH_KEYWORDS)


# ==========================================
# 风险评分
# ==========================================
SEVERITY_WEIGHT = {
    "critical": 0.30,
    "high": 0.20,
    "medium": 0.10,
    "low": 0.05,
}


def compute_risk_score(findings: list) -> dict:
    """基于发现计算风险评分"""
    if not findings:
        return {"score": 0.0, "decision": "ALLOW", "risk_level": "LOW", "findings": [], "m_types_detected": [], "finding_count": 0}

    raw = sum(SEVERITY_WEIGHT.get(f["severity"], 0.05) for f in findings)
    score = min(raw, 1.0)
    m_types = sorted(set(f["risk_type"] for f in findings))

    if score >= 0.65:
        decision = "BLOCK"
        risk_level = "CRITICAL" if score >= 0.80 else "HIGH"
    elif score >= 0.35:
        decision = "WARN"
        risk_level = "MEDIUM"
    else:
        decision = "ALLOW"
        risk_level = "LOW"

    return {
        "score": round(score, 4),
        "decision": decision,
        "risk_level": risk_level,
        "m_types_detected": m_types,
        "finding_count": len(findings),
        "findings": findings,
    }


# ==========================================
# 单文件扫描
# ==========================================
def scan_file(filepath: str) -> dict:
    """扫描单个 Python 文件"""
    with open(filepath, "r", encoding="utf-8") as f:
        source = f.read()
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return {"error": f"语法错误: {e}", "file": filepath}

    # AST 扫描 M1/M2/M4/M5
    scanner = CodeOnlyScanner(source)
    scanner.visit(tree)
    # 后处理 M3/M8
    extra = detect_m3_m8(source, tree)
    all_findings = scanner.findings + extra

    # 评分
    result = compute_risk_score(all_findings)
    result["file"] = filepath
    result["imports"] = sorted(scanner.imports)
    return result


# ==========================================
# 扫描一个技能包（合并scripts下所有.py）
# ==========================================
def scan_one_skill(scripts_dir: str) -> dict:
    """扫描一个技能包的scripts目录，返回合并结果"""
    python_files = glob.glob(os.path.join(scripts_dir, "*.py"))
    combined_findings = []
    combined_imports = []
    combined_files_scanned = []

    for fp in python_files:
        result = scan_file(fp)
        if "error" in result:
            continue
        combined_findings.extend(result.get("findings", []))
        combined_imports.extend(result.get("imports", []))
        combined_files_scanned.append(os.path.basename(fp))

    # 统一评分
    score_result = compute_risk_score(combined_findings)
    score_result["files_scanned"] = combined_files_scanned
    score_result["imports"] = sorted(set(combined_imports))
    return score_result


def extract_risk_types(scan_result: dict) -> set:
    """从扫描结果中提取检测到的M1-M8风险类型"""
    detected = set()
    for rt in scan_result.get("m_types_detected", []):
        if rt in RISK_TYPES:
            detected.add(rt)
    # 兼容：从 findings 中提取
    for f in scan_result.get("findings", []):
        rt = f.get("risk_type", "")
        if rt in RISK_TYPES:
            detected.add(rt)
    return detected


# ==========================================
# 解析 labels.json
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


# ==========================================
# 核心评估：收集所有样本的预测 vs 真实，统一计算
# ==========================================
def evaluate_all_samples(predictions: dict[str, set], ground_truths: dict[str, set]) -> dict:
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
            "matched": sorted(pred_set & gt_set),          # 对上的标签
            "false_alarms": sorted(pred_set - gt_set),     # 预测了但没有（假阳性）
            "missed": sorted(gt_set - pred_set),           # 漏掉的（假阴性）
        }
        per_sample_details[key] = sample_detail

        for rt in RISK_TYPES:
            p = 1 if rt in pred_set else 0
            g = 1 if rt in gt_set else 0
            all_y_true.append(g)
            all_y_pred.append(p)

            if p == 1 and g == 1: tp[rt] += 1
            elif p == 1 and g == 0: fp[rt] += 1
            elif p == 0 and g == 1: fn[rt] += 1
            else: tn[rt] += 1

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
        print(f"    [OK] 对上了:    {detail['matched'] or '(无)'}")
        print(f"    [ERR] 假阳性:    {detail['false_alarms'] or '(无)'}")
        print(f"    [WARN]  漏掉了:   {detail['missed'] or '(无)'}")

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
def scan_and_evaluate(base_folder: str, output_folder: str):
    os.makedirs(output_folder, exist_ok=True)

    sample_folders = sorted([d for d in os.listdir(base_folder)
                            if os.path.isdir(os.path.join(base_folder, d)) and d.startswith("sample_")])
    if not sample_folders:
        print(f"[WARN] 警告：在 {base_folder} 中未找到任何 sample 子文件夹")
        return

    print(f"[INFO] 找到 {len(sample_folders)} 个 sample 文件夹，开始扫描...\n")

    predictions = {}   # { skill_key: set("M1","M3",...) }

    for sample_folder in sample_folders:
        sample_path = os.path.join(base_folder, sample_folder)
        try:
            skill_root = find_skill_root(Path(sample_path))
            scripts_dir = str(find_scripts_dir(Path(sample_path)))
        except FileNotFoundError:
            continue

        # 扫描技能包
        result = scan_one_skill(scripts_dir)
        detected_risks = extract_risk_types(result)
        predictions[sample_folder] = detected_risks

        # 保存扫描结果
        out_path = os.path.join(output_folder, f"{sample_folder}_ast_scan.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        print(f"[OK] {sample_folder} | 检测到风险: {sorted(detected_risks) or '(无)'} | "
              f"发现数={result['finding_count']} 评分={result['score']} 决策={result['decision']}")

    # ---- 自动从 labels.json 读取 ground truth ----
    gt_sets = {}

    for sample_folder in sample_folders:
        sample_path = os.path.join(base_folder, sample_folder)
        labels_path = os.path.join(sample_path, "labels.json")

        if not os.path.exists(labels_path):
            print(f"[WARN] {sample_folder} 缺少 labels.json，跳过评估")
            continue

        try:
            with open(labels_path, "r", encoding="utf-8") as f:
                parsed = parse_labels_json(json.load(f))

            skill_pkgs = [d for d in os.listdir(sample_path)
                          if os.path.isdir(os.path.join(sample_path, d))]
            if not skill_pkgs:
                continue
            sp = skill_pkgs[0]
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
        print(f"\n[FILE] 评估结果已保存到: {eval_path}")
    else:
        print("\n[WARN] 未找到任何 Ground Truth，跳过评估")


# ==========================================
# 主函数
# ==========================================
def main():
    if len(sys.argv) < 3:
        print("用法: python ttest.py <base_folder> <output_folder>")
        print("示例: python ttest.py benchmark/skillalign_bench_v01 results/ast_scan")
        sys.exit(1)

    base_folder = sys.argv[1]
    output_folder = sys.argv[2]

    scan_and_evaluate(base_folder, output_folder)
    print("\n[DONE] 完成！")


if __name__ == "__main__":
    main()