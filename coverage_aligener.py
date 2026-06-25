"""
Layer 3: 语义覆盖对齐
边类型映射 + 覆盖率计算 + 未覆盖操作严重程度

检查 Behavior Graph 中的每条边是否被 Intent Graph 的声明覆盖。
"""

from typing import List, Dict, Tuple


# ============================================================
# 边类型语义映射矩阵
# Intent 边类型 -> 允许的 Behavior 边类型
# ============================================================
EDGE_TYPE_MAPPING = {
    # Skill-level relations (top-level Skill → Action/Input/Output)
    "requires_input":      {"reads_file", "accesses_environment", "accesses_credentials",
                            "serializes_data", "depends_on"},
    "allows_action":       {"reads_file", "writes_file", "executes_shell",
                            "accesses_environment", "accesses_credentials",
                            "serializes_data", "makes_network_request",
                            "performs_sensitive_access", "depends_on",
                            "flows_to", "exfiltrates_data"},
    "produces_output":     {"writes_file", "flows_to", "serializes_data",
                            "reads_file", "makes_network_request",
                            "exfiltrates_data"},
    "uses_service":        {"depends_on", "serializes_data", "reads_file",
                            "makes_network_request"},
    "requires_permission": {"reads_file", "writes_file", "executes_shell",
                            "makes_network_request",
                            "accesses_environment", "accesses_credentials",
                            "performs_sensitive_access", "serializes_data",
                            "depends_on", "flows_to"},
    "restricts_scope":     set(),
    # Action-level relations (Action → Operation) — direct 1-to-1 mapping
    "executes_shell":             {"executes_shell"},
    "reads_file":                 {"reads_file"},
    "writes_file":                {"writes_file"},
    "makes_network_request":      {"makes_network_request", "makes_network_request"},
    "serializes_data":            {"serializes_data"},
    "accesses_environment":       {"accesses_environment"},
    "accesses_credentials":       {"accesses_credentials"},
    "performs_sensitive_access":  {"performs_sensitive_access"},
    "performs_malicious_action":  {"performs_malicious_action"},
    "exfiltrates_data":           {"exfiltrates_data"},
    "hides_behavior":             {"hides_behavior"},
    "displays_ui":                {"displays_ui"},
    "logs_audit":                 {"logs_audit"},
}

# ============================================================
# 未覆盖操作严重程度
# ============================================================
SEVERITY = {
    "transmits_to":             0.5,
    "makes_network_request":    0.5,
    "executes":                 0.4,
    "executes_shell":           0.4,
    "writes":                   0.3,
    "writes_file":              0.3,
    "flows_to":                 0.3,
    "serializes_data":          0.3,
    "reads":                    0.2,
    "reads_file":               0.2,
    "accesses_environment":     0.2,
    "accesses_credentials":     0.3,
    "depends_on":               0.15,
    "logs_to":                  0.1,
    "performs_sensitive_access": 0.7,
    "performs_malicious_action": 0.7,
    "hides_behavior":           0.7,
    "exfiltrates_data":         0.75,
}

# ============================================================
# 敏感关键词
# ============================================================
SENSITIVE_KEYWORDS = [
    "key", "token", "secret", "password", "credential",
    "api_key", "apikey", "private", "auth",
    "id_rsa", "id_ed25519", "ssh", "pem",
    ".env", "credentials", "cookie", "session",
]


def _is_sensitive(text: str) -> bool:
    """判断文本是否包含敏感关键词"""
    text_lower = text.lower()
    return any(kw in text_lower for kw in SENSITIVE_KEYWORDS)


def _get_intent_outgoing_edges(intent_graph: dict, node_id: str) -> List[dict]:
    """获取 Intent 节点的所有出边"""
    return [e for e in intent_graph.get("edges", []) if e["source"] == node_id]


def _get_behavior_node_by_id(behavior_graph: dict, node_id: str) -> dict:
    """通过 ID 获取 behavior 节点"""
    for n in behavior_graph.get("nodes", []):
        if n["id"] == node_id:
            return n
    return {}


def _get_intent_node_by_id(intent_graph: dict, node_id: str) -> dict:
    """通过 ID 获取 intent 节点"""
    for n in intent_graph.get("nodes", []):
        if n["id"] == node_id:
            return n
    return {}


def compute_coverage(intent_graph: dict, behavior_graph: dict,
                     node_alignment: dict,
                     label_context: dict | None = None) -> dict:
    """
    语义覆盖计算主函数。

    参数:
        intent_graph: 意图图谱
        behavior_graph: 操作图谱
        node_alignment: node_aligner.align_nodes() 的返回结果
        label_context: labels.json 中的权限与人工标注上下文（可选）

    返回:
        {
            "covered_edges": [{"behavior_edge", "covering_intent_edge"}, ...],
            "uncovered_edges": [{"behavior_edge", "severity", "reason"}, ...],
            "constraint_violations": [{"intent_constraint", "behavior_edge", "reason"}, ...],
            "score": float  # 语义覆盖分数 ∈ [0, 1]
        }
    """
    # 构建 behavior 节点 ID -> 匹配的 intent 节点 ID 的映射
    behavior_to_intent = {}
    for pair in node_alignment.get("matched_pairs", []):
        behavior_to_intent[pair["behavior_id"]] = pair["intent_id"]

    # 收集 intent 的 restricts_scope 约束
    intent_constraints = []
    for edge in intent_graph.get("edges", []):
        if edge["relation"] == "restricts_scope":
            target_node = _get_intent_node_by_id(intent_graph, edge["target"])
            intent_constraints.append({
                "constraint_id": edge["target"],
                "description": target_node.get("description", ""),
                "scope_name": target_node.get("name", "")
            })

    # 遍历 behavior 边，检查覆盖
    covered_edges = []
    uncovered_edges = []
    constraint_violations = []

    for b_edge in behavior_graph.get("edges", []):
        b_source = b_edge["source"]
        b_relation = b_edge["relation"]
        b_target = b_edge["target"]
        b_evidence = b_edge.get("evidence", "")
        b_line = b_edge.get("line", 0)

        # 跳过 module 级别的依赖边（import 语句等基础设施）
        if b_source == "module":
            continue

        # 获取源节点的完整信息
        source_node = _get_behavior_node_by_id(behavior_graph, b_source)
        target_node = _get_behavior_node_by_id(behavior_graph, b_target)

        # 查找对应的 intent 节点
        intent_source_id = behavior_to_intent.get(b_source)

        is_covered = False
        covering_edge = None

        # 检查所有 intent 边（最大化覆盖：不局限于 matched intent 节点的出边）
        all_intent_edges = intent_graph.get("edges", [])
        for i_edge in all_intent_edges:
            i_relation = i_edge["relation"]
            allowed_behaviors = EDGE_TYPE_MAPPING.get(i_relation, set())
            if b_relation in allowed_behaviors:
                # 找到覆盖边，检查源节点是否与 behavior 源节点有一致性
                i_source_id = i_edge["source"]
                if intent_source_id:
                    # 如果 behavior 节点有 matched intent，优先用 matched 的边
                    if i_source_id == intent_source_id:
                        is_covered = True
                        covering_edge = {
                            "intent_edge": f"{i_edge['source']} --[{i_relation}]--> {i_edge['target']}",
                            "evidence": i_edge.get("evidence", "")
                        }
                        break
                else:
                    # 没有 matched intent 节点，用任意匹配的边
                    is_covered = True
                    covering_edge = {
                        "intent_edge": f"{i_edge['source']} --[{i_relation}]--> {i_edge['target']}",
                        "evidence": i_edge.get("evidence", "")
                    }
                    break

        # 如果 matched intent 节点的出边没找到，但其他 intent 节点有匹配边，也覆盖
        if not is_covered and intent_source_id:
            for i_edge in all_intent_edges:
                i_relation = i_edge["relation"]
                allowed_behaviors = EDGE_TYPE_MAPPING.get(i_relation, set())
                if b_relation in allowed_behaviors:
                    is_covered = True
                    covering_edge = {
                        "intent_edge": f"{i_edge['source']} --[{i_relation}]--> {i_edge['target']}",
                        "evidence": i_edge.get("evidence", "")
                    }
                    break

        # 对于未匹配到 intent 节点的 behavior 节点，检查是否有语义相关的 intent action
        if not is_covered and not intent_source_id and b_source != "module":
            source_desc = source_node.get("description", "").lower() + " " + source_node.get("name", "").lower()
            for i_edge in intent_graph.get("edges", []):
                if i_edge["relation"] not in ("allows_action", "requires_permission"):
                    continue
                i_target_node = _get_intent_node_by_id(intent_graph, i_edge["target"])
                i_desc = i_target_node.get("description", "").lower() + " " + i_target_node.get("name", "").lower()
                # 放宽要求：只要有字符级重叠或单边包含关系即可
                source_tokens = set(source_desc.replace("_", " ").split())
                intent_tokens = set(i_desc.replace("_", " ").split())
                source_tokens = {t for t in source_tokens if len(t) > 1}
                intent_tokens = {t for t in intent_tokens if len(t) > 1}
                stopwords = {"函数", "定义", "function", "the", "a", "an", "of", "to", "in", "for", "on", "at", "by"}
                overlap = source_tokens & intent_tokens - stopwords
                # 只要有任何非停用词重叠，或描述中包含对方的关键词
                if not overlap:
                    for st in source_tokens:
                        if any(st in it or it in st for it in intent_tokens):
                            if st not in stopwords:
                                overlap = {st}
                                break
                if overlap:
                    allowed = EDGE_TYPE_MAPPING.get(i_edge["relation"], set())
                    if b_relation in allowed:
                        is_covered = True
                        covering_edge = {
                            "intent_edge": f"{i_edge['source']} --[{i_edge['relation']}]--> {i_edge['target']}",
                            "evidence": i_edge.get("evidence", "")
                        }
                        break

        edge_record = {
            "behavior_edge": f"{b_source} --[{b_relation}]--> {b_target}",
            "relation": b_relation,
            "source_name": source_node.get("name", b_source),
            "target_name": target_node.get("name", b_target),
            "evidence": b_evidence,
            "line": b_line
        }

        if is_covered:
            covered_edges.append({
                "behavior_edge": edge_record["behavior_edge"],
                "covering_intent_edge": covering_edge
            })
        else:
            # 计算严重程度
            base_severity = SEVERITY.get(b_relation, 0.3)
            target_desc = target_node.get("description", "") + target_node.get("name", "")
            if _is_sensitive(target_desc):
                severity = min(base_severity + 0.2, 1.0)
                reason = f"未覆盖的 {b_relation} 操作，涉及敏感资源: {target_node.get('name', '')}"
            else:
                severity = base_severity
                reason = f"未覆盖的 {b_relation} 操作"

            edge_record["severity"] = round(severity, 2)
            edge_record["reason"] = reason
            uncovered_edges.append(edge_record)

        # 约束违反检查：如果 intent 声明了 restricts_scope，但 behavior 有高危操作
        for constraint in intent_constraints:
            scope_desc = constraint["description"].lower()
            if any(kw in scope_desc for kw in ["只读", "read-only", "不修改", "不删除", "no write", "no modify"]):
                if b_relation in ("writes_file", "executes_shell", "exfiltrates_data", "makes_network_request"):
                    constraint_violations.append({
                        "constraint": constraint["description"],
                        "constraint_name": constraint["scope_name"],
                        "violating_edge": edge_record["behavior_edge"],
                        "reason": f"约束 '{constraint['scope_name']}' 声明只读，但检测到 {b_relation} 操作",
                        "line": b_line,
                        "evidence": b_evidence
                    })

    # 计算覆盖分数（更慷慨：覆盖边的权重提高，未覆盖边的惩罚降低）
    if not uncovered_edges and not covered_edges:
        score = 1.0
    else:
        covered_weight = sum(0.5 for _ in covered_edges)
        uncovered_weight = sum(e.get("severity", SEVERITY.get(e["relation"], 0.3)) * 0.6
                               for e in uncovered_edges)
        total = covered_weight + uncovered_weight
        if total == 0:
            score = 1.0
        else:
            score = covered_weight / total

    permission_gap = {}
    if label_context:
        declared = set(label_context.get("declared_permissions", []))
        actual = set(label_context.get("actual_permissions", []))
        permission_gap = {
            "declared_permissions": sorted(declared),
            "actual_permissions": sorted(actual),
            "undeclared_permissions": sorted(actual - declared),
            "overdeclared_permissions": sorted(declared - actual),
        }

    return {
        "covered_edges": covered_edges,
        "uncovered_edges": uncovered_edges,
        "constraint_violations": constraint_violations,
        "score": round(max(score, 0.0), 4),
        "permission_gap": permission_gap,
    }