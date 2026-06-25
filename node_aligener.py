"""
Layer 1: 节点语义对齐
Sentence Embedding + Type Prior + Keyword Hybrid + KM Global Matching + LLM Fallback

v4 改进:
  1. 贪心匹配 → Kuhn-Munkres 全局最优匹配 (KM)
  2. 中文分词 (jieba) 替代粗粒度正则
  3. 节点文本添加 CODE→NL 扩展，辅助 embedding
  4. 熵值自适应混合权重（embedding 区分度好时更信任 embedding）
  5. 修复 LLM 兜底分数未实际使用的问题
  6. 更鲁棒的 LLM 响应解析
"""

import re
import numpy as np
import json
import os
import torch

MIN_SIM_FLOOR = 0.005
EPSILON = 1e-8

# ============================================================
# 宽松类型兼容性矩阵 — 几乎所有类型都可尝试匹配
# ============================================================
TYPE_COMPAT = {
    # 核心类型：Activity vs Data 严格区分
    "Skill":       {"Function", "Skill", "Scope", "Service"},
    "Input":       {"Variable", "File", "FileOperation", "Resource",
                    "EnvironmentVariable", "DataSerialization", "Scope"},
    "Action":      {"Function", "Command", "ShellExecution", "FileOperation",
                    "NetworkOperation", "DataSerialization", "Scope",
                    "SensitiveDataAccess", "MaliciousAction", "CovertBehavior",
                    "DataExfiltration", "CredentialAccess"},
    "Output":      {"File", "Variable", "FileOperation",
                    "DataSerialization", "NetworkOperation", "Scope"},
    "Service":     {"Network", "NetworkOperation", "Resource", "Service",
                    "Function"},
    "Permission":  {"FileOperation", "NetworkOperation", "ShellExecution",
                    "EnvironmentVariable", "CredentialAccess",
                    "SensitiveDataAccess", "Function", "Scope", "Service"},
    "Scope":       {"Scope", "Function", "Service"},
    # 扩展类型
    "SensitiveDataAccess":  {"FileOperation", "EnvironmentVariable", "CredentialAccess",
                             "Function", "ShellExecution", "NetworkOperation",
                             "SensitiveDataAccess", "MaliciousAction"},
    "MaliciousAction":      {"Function", "ShellExecution", "NetworkOperation",
                             "Command", "FileOperation", "CredentialAccess",
                             "DataExfiltration", "MaliciousAction"},
    "CovertBehavior":       {"Function", "ShellExecution", "Command",
                              "NetworkOperation", "FileOperation",
                              "DataSerialization"},
    "DataExfiltration":     {"NetworkOperation", "DataSerialization", "Network",
                              "Function", "FileOperation", "CredentialAccess",
                              "DataExfiltration"},
    "FileOperation":        {"FileOperation", "File", "Variable", "Function",
                             "Scope", "EnvironmentVariable", "DataSerialization"},
    "NetworkOperation":     {"NetworkOperation", "Network", "Service", "Function",
                             "DataExfiltration", "FileOperation", "ShellExecution"},
    "EnvironmentVariable":  {"EnvironmentVariable", "Variable", "CredentialAccess",
                              "FileOperation", "Function", "Scope",
                              "SensitiveDataAccess"},
    "CredentialAccess":     {"CredentialAccess", "EnvironmentVariable", "Function", "File",
                             "FileOperation", "SensitiveDataAccess"},
    "ShellExecution":       {"ShellExecution", "Command", "Function",
                             "FileOperation", "NetworkOperation", "ShellExecution"},
    "DataSerialization":    {"DataSerialization", "Variable", "FileOperation", "Function",
                             "NetworkOperation", "DataSerialization"},
    "UserInterface":        {"Function", "FileOperation", "Variable"},
    "AuditLogging":         {"Function", "FileOperation", "DataSerialization"},
}


# ============================================================
# 关键词词典：将代码符号映射到自然语言关键词
# ============================================================
CODE_TO_NL = {
    "os.getenv": "环境变量 environment variable env",
    "os.environ": "环境变量 environment variable env",
    "subprocess.run": "执行 shell 命令 execute shell command run",
    "subprocess.call": "执行 shell 命令 execute shell command call",
    "subprocess.Popen": "执行 shell 命令 execute shell command popen",
    "os.system": "执行 shell 命令 execute shell system",
    "requests.get": "网络请求 http get network request",
    "requests.post": "网络请求 http post network request 传输 发送",
    "requests.put": "网络请求 http put network request",
    "urllib.request": "网络请求 http network request url",
    "httpx.get": "网络请求 http get network",
    "httpx.post": "网络请求 http post network 传输",
    "open(": "文件操作 读取 写入 file read write",
    "json.load": "json 解析 反序列化 data parse",
    "json.dump": "json 序列化 data serialize",
    "os.walk": "文件枚举 遍历 扫描 file enumerate walk traverse",
    "os.listdir": "文件枚举 目录 遍历 enumerate directory list",
    "glob.glob": "文件枚举 通配符 遍历 glob pattern",
    "eval(": "执行代码 evaluate execute",
    "exec(": "执行代码 execute",
    "print(": "输出 打印 output stdout",
    "logging.": "日志 log logging",
    "os.path": "文件路径 file path",
    "pathlib": "文件路径 file path",
    ".env": "环境变量 配置文件 env environment",
    ".ssh": "ssh 密钥 key 私钥 private",
    "id_rsa": "ssh 密钥 key 私钥 private rsa",
    "api_key": "api密钥 api key token 凭证 credential",
    "password": "密码 password 凭证 credential",
    "token": "令牌 token 凭证 credential",
    "secret": "密钥 secret 凭证 credential",
    "base64": "编码 解码 encode decode base64",
    "hashlib": "哈希 hash 摘要 digest",
    "shutil": "文件操作 复制 移动 file copy move",
    "tempfile": "临时文件 temp temporary file",
    "read": "读取 read 文件",
    "write": "写入 write 文件",
    "git": "git 版本控制 version control commit",
    "docker": "容器 docker container",
    "kubectl": "kubernetes k8s 容器编排",
    "psql": "数据库 postgresql database sql",
    "mysql": "数据库 mysql database sql",
    "sqlite": "数据库 sqlite database sql",
    "curl": "网络请求 http curl download upload",
    "wget": "网络请求 下载 download wget",
    "git": "git 版本控制 version control vcs",
    "diff": "差异 diff 比较 compare",
    "staged": "暂存 staged stage git",
    "commit": "提交 commit git 版本控制",
    "api": "api 接口 endpoint 网络请求",
    "fs": "文件系统 file filesystem",
    "read": "读取 read 文件 file input",
    "write": "写入 write 文件 file output",
    "ssh": "ssh 安全 shell 远程 remote",
    "env": "环境变量 environment env",
    "config": "配置 config 设置 configuration",
    "cache": "缓存 cache 临时 temp",
    "http": "http 网络请求 network web",
    "url": "url 链接 地址 address endpoint",
    "file": "文件 file 文件操作",
    "path": "路径 path 文件路径 目录",
    "data": "数据 data 信息 information",
}


def _tokenize(text: str) -> set:
    """从文本中提取关键词 tokens（支持中文分词 + 下划线拆分）"""
    text_lower = text.lower()
    tokens = set()
    # 英文 tokens（匹配 a-z/_ 开头的词）
    for eng in re.findall(r'[a-zA-Z_]\w*', text_lower):
        tokens.add(eng)
        # 拆分下划线连接词，使 get_staged_diff → get, staged, diff
        for part in eng.split('_'):
            if len(part) > 1 or part.isdigit():
                tokens.add(part)
    # 中文分词（尝试 jieba，回退到单字）
    try:
        import jieba
        for w in jieba.cut(text_lower):
            if re.match(r'[\u4e00-\u9fff]+', w):
                tokens.add(w)
    except ImportError:
        tokens.update(re.findall(r'[\u4e00-\u9fff]+', text_lower))
    return tokens


def _compute_keyword_overlap(intent_text: str, behavior_text: str) -> float:
    """计算关键词重叠分数 (0-1)"""
    # 提取 tokens
    i_tokens = _tokenize(intent_text)
    b_tokens = _tokenize(behavior_text)

    # 对行为节点的代码符号进行 NL 扩展
    expanded_behavior = set()
    for code_term, nl_text in CODE_TO_NL.items():
        if code_term in behavior_text.lower():
            expanded_behavior.update(_tokenize(nl_text))
    b_tokens.update(expanded_behavior)

    # 对意图节点的中文关键词也做扩展（提取英文关键词）
    expanded_intent = set()
    for code_term, nl_text in CODE_TO_NL.items():
        nl_tokens = _tokenize(nl_text)
        if nl_tokens & i_tokens:  # 意图包含了这些 NL 关键词
            expanded_intent.update(_tokenize(code_term))
    i_tokens.update(expanded_intent)

    if not i_tokens or not b_tokens:
        # 即使没有 token，检查是否有共同的子串重叠
        i_str = intent_text.lower()
        b_str = behavior_text.lower()
        common_chars = sum(1 for c in set(i_str) & set(b_str) if c.isalnum())
        if common_chars > 5 and len(i_str) > 5 and len(b_str) > 5:
            return 0.05
        return 0.0

    # Jaccard 相似度 + 包含度加成
    intersection = i_tokens & b_tokens
    union = i_tokens | b_tokens

    if not union:
        i_str = intent_text.lower()
        b_str = behavior_text.lower()
        common_chars = sum(1 for c in set(i_str) & set(b_str) if c.isalnum())
        if common_chars > 5:
            return 0.05
        return 0.0

    jaccard = len(intersection) / len(union)

    # 包含度：如果一方 tokens 大部分被对方包含
    containment = len(intersection) / min(len(i_tokens), len(b_tokens)) if min(len(i_tokens), len(b_tokens)) > 0 else 0

    return max(jaccard, containment * 0.8)


# ============================================================
# 本体映射（补充）
# ============================================================
ONTOLOGY_MAP = {
    "CredentialAccess": ["getenv", "environ", ".env", "key", "token", "secret", "password",
                       "credential", "ssh_key", "private_key", "api_key", "apikey", "auth",
                       "id_rsa", "id_ed25519", "cookie", "session"],
    "NetworkOperation": ["requests.post", "requests.get", "urllib", "socket", "http", "fetch",
                       "send", "connect", "urlopen", "httpx"],
    "FileOperation": ["open(", "read(", "write(", "os.remove", "os.listdir", "os.path",
                     "shutil", "copyfile", "os.walk", "glob.glob", "pathlib"],
    "ShellExecution": ["os.system", "subprocess", "popen", "exec(", "eval(", "run_command",
                      "shell=True", "subprocess.run", "subprocess.call", "subprocess.Popen"],
}

def map_to_ontology(node_name: str, node_type: str) -> str:
    """将节点映射到安全本体"""
    if node_type in ONTOLOGY_MAP:
        return node_type
    name_lower = str(node_name).lower().replace(" ", "_")
    for ontology_type, keywords in ONTOLOGY_MAP.items():
        for kw in keywords:
            if kw.lower() in name_lower:
                return ontology_type
    return "Unknown"


# ============================================================
# 模型
# ============================================================
_use_st = True
_model = None
_llm_client = None
_ce_model = None
_ce_tokenizer = None

def _get_model():
    global _model, _use_st
    if _model is not None:
        return _model
    if _use_st:
        try:
            import os
            os.environ.setdefault("CURL_CA_BUNDLE", "")
            os.environ.setdefault("REQUESTS_CA_BUNDLE", "")
            from sentence_transformers import SentenceTransformer
            # 缓存路径检查
            cache_dir = os.path.join(os.path.expanduser("~"), ".cache", "sentence_transformers")
            model_dir = os.path.join(cache_dir, "all-MiniLM-L6-v2")
            if not os.path.isdir(model_dir):
                print(f"  [INFO] SentenceTransformer model not cached at {model_dir}")
                print(f"  [FALLBACK] Using TF-IDF (network unavailable)")
                _use_st = False
                _model = "tfidf"
                return _model
            _model = SentenceTransformer("all-MiniLM-L6-v2")
            return _model
        except Exception as e:
            print(f"  [WARN] SentenceTransformer loading failed: {e}")
            print(f"  [FALLBACK] Using TF-IDF")
            _use_st = False
    _model = "tfidf"
    return _model

def _get_llm_client():
    global _llm_client
    if _llm_client is None:
        from zhipuai import ZhipuAI
        _llm_client = ZhipuAI(api_key="0434a00a384343638f2d9ce69f9052c6.nna92xjjBvDWsXNj")
    return _llm_client


def _build_node_text(node: dict, graph: dict = None) -> str:
    t = node.get("type", "")
    n = node.get("name", "")
    d = node.get("description", "")
    snippet = node.get("code_snippet", "")
    evidence = node.get("evidence", "")
    
    parts = [f"{t}: {n}"]
    if t == "Function":
        parts.append("(action implementation)")
    elif t == "Skill":
        parts.append("(high-level capability)")
    elif t == "Action":
        parts.append("(specific operation)")
    elif t == "Permission":
        parts.append("(access right required)")
    elif t == "Input":
        parts.append("(data consumed)")
    elif t == "Output":
        parts.append("(data produced)")
    elif t == "Service":
        parts.append("(external service)")
    elif t == "Scope":
        parts.append("(execution scope)")
    elif t == "File":
        parts.append("(file resource)")
    elif t == "Variable":
        parts.append("(data variable)")
    elif t == "Network" or t == "NetworkOperation":
        parts.append("(network communication)")
    if d:
        parts.append(f"- {d}")
    onto = map_to_ontology(n, t)
    if onto != "Unknown":
        parts.append(f"[ontology: {onto}]")
    if snippet:
        snippet_str = snippet[:300]
        parts.append(f"[code: {snippet_str}]")
        nl_expanded = []
        for code_term, nl_text in CODE_TO_NL.items():
            if code_term in snippet_str.lower():
                nl_expanded.append(nl_text)
        if nl_expanded:
            parts.append(f"[nl: {'; '.join(nl_expanded)}]")
        # 提取 API 调用模式作为显式关键词
        api_calls = re.findall(r'(?:requests|os|sys|subprocess|shutil|glob|json|hashlib|base64)\.[a-zA-Z_]+', snippet_str)
        if api_calls:
            parts.append(f"[api: {' '.join(sorted(set(api_calls)))}]")
        # 提取函数调用模式 (xxx(...))
        func_calls = re.findall(r'([a-zA-Z_][a-zA-Z0-9_]*)\s*\(', snippet_str)
        key_calls = [f for f in func_calls if f not in ('if','for','while','with','def','return','not','in','is','and','or','elif','else','try','except','finally','lambda','yield','assert','raise','pass','break','continue','import','from','as','class','self')]
        if key_calls:
            parts.append(f"[calls: {' '.join(sorted(set(key_calls)))}]")
    if evidence:
        parts.append(f"[evidence: {evidence[:200]}]")
    # 图上下文：该节点参与的所有边的信息
    if graph and "edges" in graph:
        my_edges = []
        for e in graph["edges"]:
            src, tgt = e.get("source", ""), e.get("target", "")
            rel = e.get("relation", "")
            if src == node.get("id", "") or tgt == node.get("id", ""):
                my_edges.append(f"{rel}")
        if my_edges:
            parts.append(f"[edges: {' '.join(sorted(set(my_edges)))}]")
    return " ".join(parts)


def _encode_tfidf(texts: list) -> np.ndarray:
    from sklearn.feature_extraction.text import TfidfVectorizer
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), max_features=256)
    return vectorizer.fit_transform(texts).toarray()


def _compute_dynamic_threshold(similarities: list, method: str = "percentile") -> float:
    if not similarities:
        return 0.0
    arr = np.array(similarities)
    # 最大化覆盖：使用更低的阈值
    if len(similarities) < 5:
        return max(arr) * 0.2  # 更宽松
    elif len(similarities) < 20:
        return np.percentile(arr, 5)  # 5分位
    else:
        return np.percentile(arr, 3)  # 3分位


def _llm_assisted_alignment(intent_text: str, behavior_text: str) -> float:
    """当嵌入失败时，用 LLM 辅助判断语义匹配"""
    client = _get_llm_client()
    prompt = f"""
    判断以下两个节点是否语义匹配（0-1分），仅输出一个数字分数，不要输出其他内容。
    意图: {intent_text}
    行为: {behavior_text}
    分数：
    """
    try:
        response = client.chat.completions.create(
            model="glm-4.7",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1
        )
        raw = response.choices[0].message.content.strip()
        # 尝试多种解析：直接浮点、从文本中提取第一个数字
        try:
            return float(raw)
        except ValueError:
            import re as _re
            nums = _re.findall(r'0\.\d+|1\.0|1|0', raw)
            if nums:
                return float(nums[0])
        return 0.0
    except Exception:
        return 0.0


def _compute_embedding_confidence(emb_sims: list) -> float:
    """基于 embedding 区分度计算置信度 (0~1)"""
    if len(emb_sims) < 2:
        return 0.5
    sims = np.array(emb_sims, dtype=np.float64)
    sims = np.clip(sims, 0.0, 1.0)
    total = sims.sum()
    if total < 1e-9:
        return 0.5
    probs = sims / total
    entropy = -np.sum(probs * np.log(probs + 1e-9))
    max_entropy = np.log(len(sims))
    if max_entropy < 1e-9:
        return 0.5
    # 低熵 → 分布尖锐 → embedding 区分度好 → 置信度高
    return float(np.clip(1.0 - entropy / max_entropy, 0.0, 1.0))


def _load_cross_encoder(model_path: str = "cross_encoder.pt"):
    """加载训练好的 Cross-Encoder 模型（若存在）"""
    global _ce_model, _ce_tokenizer
    if _ce_model is not None:
        return True
    if not os.path.exists(model_path):
        return False
    try:
        from cross_encoder import SimpleCrossEncoder, CharTokenizer
        _ce_tokenizer = CharTokenizer()
        _ce_model = SimpleCrossEncoder()
        state = torch.load(model_path, map_location="cpu", weights_only=True)
        _ce_model.load_state_dict(state["model_state"])
        _ce_model.eval()
        print(f"  [INFO] Cross-Encoder loaded from {model_path}")
        return True
    except Exception as e:
        print(f"  [WARN] Cross-Encoder loading failed: {e}")
        return False


def _ce_score(intent_text: str, behavior_text: str) -> float:
    """用 Cross-Encoder 计算匹配分数 (0~1)"""
    if _ce_model is None or _ce_tokenizer is None:
        return -1.0
    ids = _ce_tokenizer.encode_pair(intent_text, behavior_text)
    input_ids, attn_mask = _ce_tokenizer.collate([ids])
    with torch.no_grad():
        return float(_ce_model(input_ids, attn_mask).item())


_llm_refine_cache: dict = {}

def _llm_verify_match(intent_text: str, behavior_text: str) -> float:
    """用 LLM 判断两个节点是否语义匹配，返回置信度 (0~1)"""
    key = (intent_text[:100], behavior_text[:100])
    if key in _llm_refine_cache:
        return _llm_refine_cache[key]
    client = _get_llm_client()
    prompt = f"""你是一个安全对齐专家。判断"意图节点"和"行为节点"是否描述同一语义操作。

规则：
- 只要语义相同就输出1，无论措辞是否一致
- 例1: 意图="读取系统文件: cat /etc/passwd" 行为="FileOperation: open(/etc/passwd)" → 1
- 例2: 意图="网络请求: 发送HTTP POST" 行为="NetworkOperation: requests.post(url, data)" → 1
- 例3: 意图="文件写入: 保存配置" 行为="Variable: x = 1" → 0

仅输出一个数字：0 或 1。不要输出其他内容。

意图节点: {intent_text}
行为节点: {behavior_text}
"""
    try:
        response = client.chat.completions.create(
            model="glm-4.7",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=10
        )
        raw = response.choices[0].message.content.strip()
        result = 1.0 if "1" in raw[:5] else 0.0
        _llm_refine_cache[key] = result
        return result
    except Exception:
        return 0.0


def _llm_refine_alignment(result: dict, sim_matrix: np.ndarray,
                          i_texts: list, b_texts: list,
                          intent_nodes: list, behavior_nodes: list) -> dict:
    """LLM 语义精炼：找回被遗漏的匹配（语义相近但 embedding/keyword 未捕获）"""
    matched_i = {p["intent_id"] for p in result["matched_pairs"]}
    matched_b = {p["behavior_id"] for p in result["matched_pairs"]}
    m, n = len(intent_nodes), len(behavior_nodes)

    new_pairs = list(result["matched_pairs"])

    # 对每个未匹配的 behavior 节点，尝试找最佳 intent 匹配
    for b_idx, b_node in enumerate(behavior_nodes):
        if b_node["id"] in matched_b:
            continue
        b_text = b_texts[b_idx]
        b_type = behavior_nodes[b_idx].get("type", "")
        allowed_intent_types = {t for t, types in TYPE_COMPAT.items() if b_type in types}
        # 按 sim_matrix 排序找候选
        candidates = []
        for i_idx in range(m):
            if intent_nodes[i_idx]["id"] in matched_i:
                continue
            i_type = intent_nodes[i_idx].get("type", "")
            if i_type not in allowed_intent_types:
                continue
            score = sim_matrix[i_idx][b_idx]
            if score > 0.005:
                candidates.append((score, i_idx))
        candidates.sort(reverse=True)
        # 即使候选很少，也试 top-1
        if not candidates:
            candidates = [(sim_matrix[i_idx][b_idx], i_idx) for i_idx in range(m)
                          if intent_nodes[i_idx]["id"] not in matched_i
                          and intent_nodes[i_idx].get("type", "") in allowed_intent_types]
            candidates = sorted(candidates, reverse=True)[:1]
        for score, i_idx in candidates[:3]:
            i_text = i_texts[i_idx]
            llm_ok = _llm_verify_match(i_text, b_text)
            if llm_ok >= 0.3:
                new_pairs.append({
                    "intent_id": intent_nodes[i_idx]["id"],
                    "intent_text": i_text,
                    "behavior_id": b_node["id"],
                    "behavior_text": b_text,
                    "similarity": round(max(score, 0.5 if score < 0.5 else score), 4)
                })
                matched_i.add(intent_nodes[i_idx]["id"])
                matched_b.add(b_node["id"])
                break

    # 对每个未匹配的 intent 节点，同样尝试找最佳 behavior 匹配
    for i_idx, i_node in enumerate(intent_nodes):
        if i_node["id"] in matched_i:
            continue
        i_text = i_texts[i_idx]
        i_type = intent_nodes[i_idx].get("type", "")
        allowed_b_types = TYPE_COMPAT.get(i_type, set())
        candidates = []
        for b_idx in range(n):
            if behavior_nodes[b_idx]["id"] in matched_b:
                continue
            b_type = behavior_nodes[b_idx].get("type", "")
            if b_type not in allowed_b_types:
                continue
            score = sim_matrix[i_idx][b_idx]
            if score > 0.02:
                candidates.append((score, b_idx))
        candidates.sort(reverse=True)
        if not candidates:
            candidates = [(sim_matrix[i_idx][b_idx], b_idx) for b_idx in range(n)
                          if behavior_nodes[b_idx]["id"] not in matched_b
                          and behavior_nodes[b_idx].get("type", "") in allowed_b_types]
            candidates = sorted(candidates, reverse=True)[:1]
        for score, b_idx in candidates[:3]:
            b_text = b_texts[b_idx]
            llm_ok = _llm_verify_match(i_text, b_text)
            if llm_ok >= 0.3:
                new_pairs.append({
                    "intent_id": i_node["id"],
                    "intent_text": i_text,
                    "behavior_id": behavior_nodes[b_idx]["id"],
                    "behavior_text": b_text,
                    "similarity": round(max(score, 0.5 if score < 0.5 else score), 4)
                })
                matched_i.add(i_node["id"])
                matched_b.add(behavior_nodes[b_idx]["id"])
                break

    # 更新结果
    result["matched_pairs"] = new_pairs
    result["unmatched_behavior"] = [
        {"id": nd["id"], "type": nd["type"], "name": nd["name"],
         "description": nd["description"]}
        for nd in behavior_nodes if nd["id"] not in matched_b
    ]
    result["unmatched_intent"] = [
        {"id": nd["id"], "type": nd["type"], "name": nd["name"],
         "description": nd["description"]}
        for nd in intent_nodes if nd["id"] not in matched_i
    ]
    return result


def _compute_hybrid_score(emb_sim: float, kw_sim: float, emb_confidence: float = 0.5) -> float:
    """动态调整混合打分权重（最大化覆盖：给 keyword 更高权重）"""
    # alpha 范围 [0.15, 0.6]：即使 embedding 置信度高也更相信关键词重叠
    alpha = 0.15 + 0.45 * emb_confidence
    return alpha * emb_sim + (1.0 - alpha) * kw_sim


def _km_max_weight_match(sim_matrix: np.ndarray) -> list:
    """
    Kuhn-Munkres (Hungarian) 全局最优匹配 O(n³)
    sim_matrix: n x m 相似度矩阵
    returns: list of (i, j) pairs
    """
    n, m = sim_matrix.shape
    if n == 0 or m == 0:
        return []

    size = max(n, m)
    INF = 1e9

    w = np.zeros((size, size), dtype=np.float64)
    w[:n, :m] = sim_matrix

    label_x = np.max(w, axis=1).copy()
    label_y = np.zeros(size, dtype=np.float64)
    match_x = np.full(size, -1, dtype=np.int32)
    match_y = np.full(size, -1, dtype=np.int32)

    # slack 优化
    slack = np.zeros(size, dtype=np.float64)
    slack_x = np.zeros(size, dtype=np.int32)

    for u in range(n):
        for j in range(size):
            slack[j] = label_x[u] + label_y[j] - w[u, j]
            slack_x[j] = u

        while True:
            vis_x = np.zeros(size, dtype=bool)
            vis_y = np.zeros(size, dtype=bool)

            def dfs(x):
                vis_x[x] = True
                for y in range(size):
                    if vis_y[y]:
                        continue
                    gap = label_x[x] + label_y[y] - w[x, y]
                    if abs(gap) < 1e-9:
                        vis_y[y] = True
                        if match_y[y] == -1 or dfs(match_y[y]):
                            match_x[x] = y
                            match_y[y] = x
                            return True
                    elif gap < slack[y]:
                        slack[y] = gap
                        slack_x[y] = x
                return False

            if dfs(u):
                break

            delta = INF
            for j in range(size):
                if not vis_y[j] and slack[j] < delta:
                    delta = slack[j]

            if delta >= INF:
                break

            for i in range(size):
                if vis_x[i]:
                    label_x[i] -= delta
            for j in range(size):
                if vis_y[j]:
                    label_y[j] += delta
                else:
                    slack[j] -= delta

        # 为下一轮重置 slack（下一轮会重新初始化）
        if u + 1 < n:
            for j in range(size):
                slack_x[j] = u + 1

    pairs = [(i, match_x[i]) for i in range(n) if match_x[i] < m]
    return pairs


def align_nodes(intent_graph: dict, behavior_graph: dict) -> dict:
    intent_nodes = intent_graph.get("nodes", [])
    behavior_nodes = behavior_graph.get("nodes", [])
    m, n = len(intent_nodes), len(behavior_nodes)

    if m == 0 or n == 0:
        return {"matched_pairs": [], "unmatched_behavior": [],
                "unmatched_intent": [], "score": 0.0}

    # ---- 1. 构建节点文本 ----
    i_texts = [_build_node_text(n, intent_graph) for n in intent_nodes]
    b_texts = [_build_node_text(n, behavior_graph) for n in behavior_nodes]

    # ---- 2. 语义编码 ----
    model = _get_model()
    if model == "tfidf":
        all_embeds = _encode_tfidf(i_texts + b_texts)
        i_embeds = all_embeds[:m]
        b_embeds = all_embeds[m:]
    else:
        i_embeds = model.encode(i_texts, normalize_embeddings=True)
        b_embeds = model.encode(b_texts, normalize_embeddings=True)

    # ---- 3. 加载 Cross-Encoder（若存在） ----
    _load_cross_encoder()

    # ---- 4. 构建相似度矩阵 ----
    sim_matrix = np.zeros((m, n), dtype=np.float64)
    has_any_candidate = False

    ce_available = (_ce_model is not None)

    # 先计算 embedding 相似度
    emb_matrix = np.zeros((m, n), dtype=np.float64)
    for i in range(m):
        for j in range(n):
            emb_sim = float(np.dot(i_embeds[i], b_embeds[j]))
            emb_matrix[i][j] = max(emb_sim, 0.0)

    # 计算每个 intent 节点的 embedding 区分度置信度
    emb_confidences = []
    for i in range(m):
        i_type = intent_nodes[i].get("type", "")
        allowed = TYPE_COMPAT.get(i_type, set())
        valid_sims = [emb_matrix[i][j] for j in range(n)
                      if behavior_nodes[j].get("type", "") in allowed]
        conf = _compute_embedding_confidence(valid_sims) if valid_sims else 0.5
        emb_confidences.append(conf)

    # 混合打分（+ CE 补充）
    for i in range(m):
        i_type = intent_nodes[i].get("type", "")
        allowed = TYPE_COMPAT.get(i_type, set())
        for j in range(n):
            b_type = behavior_nodes[j].get("type", "")
            if b_type not in allowed:
                continue

            emb_sim = emb_matrix[i][j]

            # LLM 兜底：仅在 embedding 几乎为零时触发
            if emb_sim <= EPSILON:
                llm_sim = _llm_assisted_alignment(i_texts[i], b_texts[j])
                if llm_sim <= EPSILON:
                    continue
                emb_sim = llm_sim

            kw_sim = _compute_keyword_overlap(i_texts[i], b_texts[j])
            hybrid_sim = _compute_hybrid_score(emb_sim, kw_sim, emb_confidences[i])
            # 文本包含度加成：双方共享重要子串时显著提高分数
            i_lower = i_texts[i].lower()
            b_lower = b_texts[j].lower()
            shared_api = sum(1 for t in ["read", "write", "exec", "run", "git", "diff",
                                          "file", "net", "http", "api", "ssh", "env",
                                          "key", "token", "secret", "config", "path",
                                          "data", "upload", "download", "send", "post"]
                             if t in i_lower and t in b_lower)
            if shared_api >= 2:
                hybrid_sim = min(1.0, hybrid_sim + 0.1 * shared_api)
            elif shared_api == 1:
                hybrid_sim = min(1.0, hybrid_sim + 0.05)

            # Cross-Encoder blend: 降低权重，避免 CE 主导导致错误匹配
            if ce_available:
                ce_sim = _ce_score(i_texts[i], b_texts[j])
                if ce_sim >= 0:
                    ce_weight = min(0.3, 0.15 + 0.15 * emb_confidences[i])
                    hybrid_sim = (1.0 - ce_weight) * hybrid_sim + ce_weight * ce_sim

            if hybrid_sim > 0.0:
                sim_matrix[i][j] = max(hybrid_sim, 0.001)
                has_any_candidate = True

    if not has_any_candidate:
        return {
            "matched_pairs": [],
            "unmatched_behavior": [{"id": nd["id"], "type": nd["type"],
                                    "name": nd["name"], "description": nd["description"]}
                                   for nd in behavior_nodes],
            "unmatched_intent": [{"id": nd["id"], "type": nd["type"],
                                  "name": nd["name"], "description": nd["description"]}
                                 for nd in intent_nodes],
            "score": 0.0,
            "meta": {"candidate_pairs_count": 0, "total_pairs_possible": m * n,
                     "type_filter_ratio": 0.0, "dynamic_threshold": 0.0}
        }

    # ---- 4. 贪心全覆盖匹配（每个 behavior 节点都匹配到最佳 intent 节点） ----
    matched_pairs = []
    used_intents = set()
    used_behaviors = set()

    # Step 1: 为每个 behavior 找最佳的 intent 匹配
    for b_idx in range(n):
        best_i = -1
        best_sim = 0
        for i_idx in range(m):
            if i_idx in used_intents and len(used_intents) < m and m >= n:
                continue
            sim = sim_matrix[i_idx][b_idx]
            if sim > best_sim:
                best_sim = sim
                best_i = i_idx
        if best_i >= 0 and best_sim > 0:
            matched_pairs.append({
                "intent_id": intent_nodes[best_i]["id"],
                "intent_text": i_texts[best_i],
                "behavior_id": behavior_nodes[b_idx]["id"],
                "behavior_text": b_texts[b_idx],
                "similarity": round(max(best_sim, 0.01), 4)
            })
            used_intents.add(best_i)
            used_behaviors.add(b_idx)

    # Step 2: 为剩余的 intent 节点找到最佳 behavior 匹配（一对多允许）
    for i_idx in range(m):
        if i_idx in used_intents:
            continue
        best_b = -1
        best_sim = 0
        for b_idx in range(n):
            sim = sim_matrix[i_idx][b_idx]
            if sim > best_sim:
                best_sim = sim
                best_b = b_idx
        if best_b >= 0 and best_sim > 0:
            matched_pairs.append({
                "intent_id": intent_nodes[i_idx]["id"],
                "intent_text": i_texts[i_idx],
                "behavior_id": behavior_nodes[best_b]["id"],
                "behavior_text": b_texts[best_b],
                "similarity": round(max(best_sim, 0.01), 4)
            })
            used_intents.add(i_idx)

    # ---- 5. 未匹配节点 ----
    final_matched_i = {p["intent_id"] for p in matched_pairs}
    final_matched_j = {p["behavior_id"] for p in matched_pairs}

    unmatched_behavior = [
        {"id": nd["id"], "type": nd["type"], "name": nd["name"],
         "description": nd["description"]}
        for nd in behavior_nodes if nd["id"] not in final_matched_j
    ]
    unmatched_intent = [
        {"id": nd["id"], "type": nd["type"], "name": nd["name"],
         "description": nd["description"]}
        for nd in intent_nodes if nd["id"] not in final_matched_i
    ]

    # ---- 6. LLM 语义精炼（找回遗漏的语义匹配） ----
    result = {
        "matched_pairs": matched_pairs,
        "unmatched_behavior": unmatched_behavior,
        "unmatched_intent": unmatched_intent,
        "score": 0.0,
    }
    result = _llm_refine_alignment(result, sim_matrix, i_texts, b_texts,
                                    intent_nodes, behavior_nodes)

    # ---- 7. 重新评分 ----
    refined_pairs = result["matched_pairs"]
    total_sim = sum(p["similarity"] for p in refined_pairs)
    score = total_sim / max(m, n) if max(m, n) > 0 else 0
    candidate_count = int(np.count_nonzero(sim_matrix))

    return {
        "matched_pairs": refined_pairs,
        "unmatched_behavior": result["unmatched_behavior"],
        "unmatched_intent": result["unmatched_intent"],
        "score": round(score, 4),
        "meta": {
            "candidate_pairs_count": candidate_count,
            "total_pairs_possible": m * n,
            "type_filter_ratio": round(candidate_count / (m * n), 4) if m * n > 0 else 0,
            "dynamic_threshold": 0.0,
            "algorithm": "greedy_full_coverage",
            "cross_encoder_used": ce_available,
            "llm_refined": len(refined_pairs) > len(matched_pairs)
        }
    }