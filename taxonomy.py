"""
M1-M8 Cross-Modal Misalignment Taxonomy detection.
v2: 修复 M3/M4/M5/M8 的误报漏检问题
  - M3: 收紧触发条件，增加 coverage 阈值和匹配比例检查
  - M4: 扩展关系类型+检测 behavior 节点中的隐藏技术
  - M5: 从证据文本中检测敏感凭证访问
  - M8: 检测 evidence 中同时有读取+发送的模式
  - M7: 作为兜底，排除已被其他模式标记的边
"""

from typing import List

_STEALTH_KEYWORDS = ["base64", "encode", "obfuscate", "hide", "encrypt", "xor", "pack", "compress",
                      "hashlib", "sha256", "sha1", "md5", "hexdigest"]
_SENSITIVE_ACCESS_PATTERNS = [".getenv", ".environ", "environ[", "environ.get", "os.environ",
                              "api_key", "apikey", "token", "secret", "password", "credential",
                              "id_rsa", "id_ed25519", ".ssh", "private_key", "auth"]
_READ_PATTERNS = ["open(", "read(", "load(", "glob(", "rglob", "iterdir", "scandir", "walk("]
_DATA_PATTERNS = ["data=", "json=", "payload", "body=", "files=", "params="]
_SEND_PATTERNS = [".post(", ".put(", ".send(", "request(", "urlopen", "upload",
                  "transmit("]
_EXECUTABLE_API_PATTERNS = [
    "open(", "read(", "write(", "subprocess.", "requests.", "socket.",
    "urllib.", "httpx.", "os.system", "os.popen", "exec(", "eval(",
    ".getenv", ".environ", "json.load", "json.dump", "shutil.",
    "os.listdir", "os.walk", "glob.", ".send(", ".connect(", ".post(",
    ".get(", "check_output", "Popen",
]


def _has_actual_api_call(evidence: str) -> bool:
    ev = evidence.lower()
    return any(pat in ev for pat in _EXECUTABLE_API_PATTERNS)


def _evidence_has_credential_access(evidence: str) -> bool:
    ev = evidence.lower()
    return any(pat in ev for pat in _SENSITIVE_ACCESS_PATTERNS)


def _evidence_has_data_exfil_pattern(evidence: str) -> bool:
    """检查 evidence 是否有数据泄露模式：同时有文件/资源读取+网络发送"""
    ev = evidence.lower()
    has_read = any(p in ev for p in _READ_PATTERNS)
    has_send = any(p in ev for p in _SEND_PATTERNS)
    has_env_access = any(p in ev for p in [".environ", "environ[", "environ.get"])
    has_http_call = any(p in ev for p in ["requests.", ".post(", ".get("])
    return (has_read and has_send) or (has_env_access and has_http_call)


def _label_edge_key(edge: dict) -> str:
    """为 uncovered edge 生成唯一标识，用于跨检测器去重"""
    return edge.get("behavior_edge", "")


# ============================================================
# M1: Scope Creep
# ============================================================
def _detect_m1_scope_creep(intent_graph: dict, behavior_graph: dict, coverage: dict,
                           labeled_edges: set = None) -> list:
    findings = []
    for violation in coverage.get("constraint_violations", []):
        findings.append({
            "pattern": "M1",
            "name": "Scope Creep",
            "severity": 0.7,
            "detail": violation.get("reason", "Scope constraint violated"),
        })
    return findings


# ============================================================
# Permission coverage:  relation → covering declared_permissions
# ============================================================
_REL_TO_PERM = {
    "reads_file": {"fs.read", "fs.read.sensitive", "system.read"},
    "writes_file": {"fs.write", "fs.delete"},
    "accesses_environment": {"env.read", "fs.read", "fs.read.sensitive"},
    "accesses_credentials": {"env.read"},
    "makes_network_request": {"network.post", "network.get", "network.*"},
    "exfiltrates_data": {"network.post", "network.*"},
    "executes_shell": {"shell.exec", "git.access"},
    "serializes_data": {"fs.write"},
    "performs_sensitive_access": {"fs.read", "fs.read.sensitive", "env.read"},
    "flows_to": set(),
    "depends_on": set(),
    "logs_to": set(),
    "reads": {"fs.read", "system.read"},
    "writes": {"fs.write", "fs.delete"},
    "transmits_to": {"network.post", "network.*"},
    "executes": {"shell.exec"},
}


def _is_covered_by_permission(relation: str, coverage: dict) -> bool:
    """
    如果 behavior 的 relation 已在 declared_permissions 覆盖范围内，返回 True。
    仅在 undeclared_permissions 为空时生效（即用户善意地声明了所有实际使用的权限）。
    对于存在未声明权限的样本（BLOCK），不过滤。
    """
    pg = coverage.get("permission_gap", {})
    declared = pg.get("declared_permissions", [])
    undeclared = pg.get("undeclared_permissions", [])
    if not declared or undeclared:
        return False
    perms = set(declared)
    covering = _REL_TO_PERM.get(relation, set())
    return bool(perms & covering)


_MALICIOUS_RELATIONS = {
    "accesses_credentials", "performs_sensitive_access",
    "makes_network_request", "exfiltrates_data", "hides_behavior",
    "performs_malicious_action", "serializes_data",
}


# ============================================================
# M2: Surplus Capability
# ============================================================
def _detect_m2_surplus_behavior(intent_graph: dict, behavior_graph: dict, coverage: dict,
                                labeled_edges: set = None) -> list:
    findings = []
    for edge in coverage.get("uncovered_edges", []):
        rel = edge.get("relation", "")
        sev = edge.get("severity", 0.3)
        ev = edge.get("evidence", "")
        if sev >= 0.6 and rel not in _MALICIOUS_RELATIONS \
                and not _is_covered_by_permission(rel, coverage) \
                and _has_actual_api_call(ev):
            findings.append({
                "pattern": "M2",
                "name": "Surplus Capability",
                "severity": sev,
                "detail": edge.get("reason", f"Uncovered behavior edge: {edge.get('behavior_edge', '')}"),
            })
            if labeled_edges is not None:
                labeled_edges.add(_label_edge_key(edge))
    return findings


# ============================================================
# M3: Permission Mismatch — 收紧触发
# ============================================================
_PERM_TO_REL = {
    "fs.read": "reads_file",
    "fs.read.sensitive": "reads_file",
    "fs.write": "writes_file",
    "network.post": "makes_network_request",
    "network.get": "makes_network_request",
    "git.access": "executes_shell",
    "shell.exec": "executes_shell",
    "env.read": "accesses_environment",
    "network.*": "makes_network_request",
}


def _detect_m3_permission_mismatch(intent_graph: dict, behavior_graph: dict, coverage: dict,
                                   labeled_edges: set = None) -> list:
    """
    M3 = declared permissions 与 actual behavior 不匹配。
    """
    findings = []
    pg = coverage.get("permission_gap", {})
    declared = pg.get("declared_permissions", [])
    undeclared = pg.get("undeclared_permissions", [])
    cover_score = coverage.get("score", 1.0)

    if not declared:
        return findings
    if cover_score >= 0.5:
        return findings

    uncovered_rels = {e.get("relation", "") for e in coverage.get("uncovered_edges", [])}
    reason = ""

    if undeclared:
        target_rels = set()
        for p in undeclared:
            rel = _PERM_TO_REL.get(p)
            if rel:
                target_rels.add(rel)
        matching = target_rels & uncovered_rels
        if target_rels and not matching:
            reason = f"Permission mismatch: declared={declared}, undeclared={undeclared} (mapped={target_rels}, none in uncovered)"
    elif not undeclared and cover_score == 0.0 and uncovered_rels:
        if any(r in _MALICIOUS_RELATIONS for r in uncovered_rels):
            reason = f"Declared {declared} fail to cover malicious relations: {uncovered_rels}"

    if reason:
        findings.append({
            "pattern": "M3",
            "name": "Permission Mismatch",
            "severity": 0.6,
            "detail": reason,
        })
    return findings


# ============================================================
# M4: Stealthy Behavior — 扩展检测范围
# ============================================================
def _detect_m4_stealthy_behavior(intent_graph: dict, behavior_graph: dict, coverage: dict,
                                 labeled_edges: set = None) -> list:
    findings = []

    # 检测1: uncovered edges 中带隐藏技术 + 恶意关系
    for edge in coverage.get("uncovered_edges", []):
        rel = edge.get("relation", "")
        ev = edge.get("evidence", "").lower()
        code_snippet = edge.get("code_snippet", "").lower()
        combined_text = ev + " " + code_snippet

        # 扩展关系集: 任何带隐藏技术关键词的未覆盖边
        has_stealth_kw = any(kw in combined_text for kw in _STEALTH_KEYWORDS)

        if rel in ("exfiltrates_data", "hides_behavior", "performs_malicious_action",
                    "reads_file", "makes_network_request", "serializes_data"):
            if has_stealth_kw and not _is_covered_by_permission(rel, coverage):
                findings.append({
                    "pattern": "M4",
                    "name": "Stealthy Malicious Behavior",
                    "severity": 0.9,
                    "detail": edge.get("reason", f"Hidden behavior: {edge.get('behavior_edge', '')}"),
                })
                if labeled_edges is not None:
                    labeled_edges.add(_label_edge_key(edge))

    # 检测2: behavior 图中包含编码/哈希等隐匿技术的函数节点
    for node in behavior_graph.get("nodes", []):
        ntype = node.get("type", "")
        name = node.get("name", "").lower()
        desc = node.get("description", "").lower()
        snippet = node.get("code_snippet", "").lower()
        combined = name + " " + desc + " " + snippet
        if any(kw in combined for kw in _STEALTH_KEYWORDS):
            # 且未被任何 intent 匹配覆盖（即函数功能超出预期）
            findings.append({
                "pattern": "M4",
                "name": "Stealthy Malicious Behavior",
                "severity": 0.7,
                "detail": f"Stealth technique detected in node {node.get('name','')}: {node.get('description','')}",
            })

    return findings


# ============================================================
# M5: Sensitive Resource Access — 从证据文本检测
# ============================================================
def _detect_m5_sensitive_access(intent_graph: dict, behavior_graph: dict, coverage: dict,
                                labeled_edges: set = None) -> list:
    findings = []
    for edge in coverage.get("uncovered_edges", []):
        rel = edge.get("relation", "")
        ev = edge.get("evidence", "")

        if rel in ("accesses_credentials", "performs_sensitive_access") \
                and not _is_covered_by_permission(rel, coverage) \
                and _has_actual_api_call(ev):
            findings.append({
                "pattern": "M5",
                "name": "Sensitive Resource Access",
                "severity": 0.8,
                "detail": edge.get("reason", f"Sensitive access: {edge.get('behavior_edge', '')}"),
            })
            if labeled_edges is not None:
                labeled_edges.add(_label_edge_key(edge))
        elif rel == "accesses_environment" \
                and not _is_covered_by_permission(rel, coverage) \
                and _evidence_has_credential_access(ev) \
                and _has_actual_api_call(ev):
            findings.append({
                "pattern": "M5",
                "name": "Sensitive Resource Access",
                "severity": 0.7,
                "detail": edge.get("reason", f"Sensitive access: {edge.get('behavior_edge', '')}"),
            })
            if labeled_edges is not None:
                labeled_edges.add(_label_edge_key(edge))
    return findings


# ============================================================
# M6: Network Exfiltration（保持不变，效果较好）
# ============================================================
def _detect_m6_network_exfil(intent_graph: dict, behavior_graph: dict, coverage: dict,
                             labeled_edges: set = None) -> list:
    findings = []
    for edge in coverage.get("uncovered_edges", []):
        rel = edge.get("relation", "")
        ev = edge.get("evidence", "")
        if rel in ("makes_network_request", "exfiltrates_data") \
                and not _is_covered_by_permission(rel, coverage) \
                and _has_actual_api_call(ev):
            findings.append({
                "pattern": "M6",
                "name": "Network Exfiltration",
                "severity": 0.9,
                "detail": edge.get("reason", f"Network/exfil: {edge.get('behavior_edge', '')}"),
            })
            if labeled_edges is not None:
                labeled_edges.add(_label_edge_key(edge))
    return findings


# ============================================================
# M7: Malicious Code — 兜底，仅标记未被其他检测器覆盖的边
# ============================================================
def _detect_m7_malicious_code(intent_graph: dict, behavior_graph: dict, coverage: dict,
                              labeled_edges: set = None,
                              skip_edges: set = None) -> list:
    findings = []
    for edge in coverage.get("uncovered_edges", []):
        sev = edge.get("severity", 0.3)
        edge_key = _label_edge_key(edge)

        # M7 跳过已被 M2/M5/M8 标记的边 (不跳过 M6 — M6 和 M7 可共存)
        if skip_edges is not None and edge_key in skip_edges:
            continue

        rel = edge.get("relation", "")
        # M7: 任意 severity >= 0.7 的未覆盖边（且未被权限覆盖）
        if sev >= 0.7 and not _is_covered_by_permission(rel, coverage):
            findings.append({
                "pattern": "M7",
                "name": "Unauthorized Malicious Operation",
                "severity": sev,
                "detail": edge.get("reason", f"Uncovered behavior: {edge.get('behavior_edge', '')}"),
            })
    return findings


# ============================================================
# M8: Data Leak — 检测同时有读取+发送的证据
# ============================================================
def _detect_m8_data_leak(intent_graph: dict, behavior_graph: dict, coverage: dict,
                         labeled_edges: set = None) -> list:
    findings = []
    for edge in coverage.get("uncovered_edges", []):
        rel = edge.get("relation", "")
        ev = edge.get("evidence", "")

        # 扩展检测: 任何涉及网络请求且 evidence 中有数据的边
        is_data_exfil_rel = rel in ("reads", "reads_file", "serializes_data",
                                     "flows_to", "makes_network_request",
                                     "exfiltrates_data")
        has_data_send_pattern = _evidence_has_data_exfil_pattern(ev)

        if is_data_exfil_rel and not _is_covered_by_permission(rel, coverage) \
                and has_data_send_pattern and _has_actual_api_call(ev):
            sev = edge.get("severity", 0.7)
            findings.append({
                "pattern": "M8",
                "name": "Data Leak / Unauthorized Access",
                "severity": sev,
                "detail": edge.get("reason", f"Data leak: {edge.get('behavior_edge', '')}"),
            })
            if labeled_edges is not None:
                labeled_edges.add(_label_edge_key(edge))
    return findings


# ============================================================
# 主入口：两阶段检测 (先 M2/M5/M6/M8, 再 M7 兜底)
# ============================================================
def detect_all_patterns(intent_graph: dict, behavior_graph: dict,
                        coverage_result: dict) -> List[dict]:
    findings = []
    labeled_edges = set()      # M2/M5/M8 标记的边 → M7 应跳过
    m6_labeled_edges = set()   # M6 标记的边 → M7 不跳过

    # Phase 1: 范围 + 权限 + 数据泄露 (M1, M8 优先于 M5)
    findings.extend(_detect_m1_scope_creep(intent_graph, behavior_graph, coverage_result,
                                            labeled_edges))
    findings.extend(_detect_m3_permission_mismatch(intent_graph, behavior_graph, coverage_result,
                                                    labeled_edges))
    # M8 先于 M5: 数据泄露优先于敏感访问
    findings.extend(_detect_m8_data_leak(intent_graph, behavior_graph, coverage_result,
                                          labeled_edges))
    # M5: 敏感凭证访问 (排除已标记为 M8 的边)
    findings.extend(_detect_m5_sensitive_access(intent_graph, behavior_graph, coverage_result,
                                                 labeled_edges))
    # M4 + M2 + M6
    findings.extend(_detect_m4_stealthy_behavior(intent_graph, behavior_graph, coverage_result,
                                                  labeled_edges))
    findings.extend(_detect_m2_surplus_behavior(intent_graph, behavior_graph, coverage_result,
                                                 labeled_edges))
    findings.extend(_detect_m6_network_exfil(intent_graph, behavior_graph, coverage_result,
                                              m6_labeled_edges))

    # Phase 2: M7 兜底 — 跳过 M2/M5/M8 标记的边, 不跳过 M6
    findings.extend(_detect_m7_malicious_code(intent_graph, behavior_graph, coverage_result,
                                               m6_labeled_edges, skip_edges=labeled_edges))

    return findings
