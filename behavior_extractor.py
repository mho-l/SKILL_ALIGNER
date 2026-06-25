import ast
import json
import os
import glob
import sys
import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple

sys.path.insert(0, str(Path(__file__).parent))
from scripts.skill_utils import find_scripts_dir


@dataclass
class BNode:
    id: str
    type: str
    name: str
    description: str
    line: int = 0
    code_snippet: str = ""
    confidence: str = "high"


@dataclass
class BEdge:
    source: str
    relation: str
    target: str
    evidence: str
    line: int = 0


@dataclass
class TrackedValue:
    value: Optional[str]
    source_type: str
    confidence: str


@dataclass
class BehaviorGraph:
    nodes: List[BNode] = field(default_factory=list)
    edges: List[BEdge] = field(default_factory=list)
    cross_script_edges: List[BEdge] = field(default_factory=list)
    _node_counter: int = 0
    script_count: int = 0
    script_names: List[str] = field(default_factory=list)
    risk_types: set = field(default_factory=set)

    def add_node(self, type: str, name: str, description: str, line: int = 0, code_snippet: str = "", confidence: str = "high") -> str:
        self._node_counter += 1
        node_id = f"b{self._node_counter}"
        self.nodes.append(BNode(
            id=node_id, type=type, name=name, description=description,
            line=line, code_snippet=code_snippet, confidence=confidence
        ))
        return node_id

    def add_edge(self, source: str, relation: str, target: str, evidence: str, line: int = 0):
        self.edges.append(BEdge(
            source=source, relation=relation, target=target,
            evidence=evidence, line=line
        ))

    def add_cross_script_edge(self, source: str, relation: str, target: str, evidence: str, line: int = 0):
        self.cross_script_edges.append(BEdge(
            source=source, relation=relation, target=target,
            evidence=evidence, line=line
        ))

    def to_dict(self) -> dict:
        return {
            "nodes": [
                {"id": n.id, "type": n.type, "name": n.name, "description": n.description,
                 "line": n.line, "code_snippet": n.code_snippet, "confidence": n.confidence}
                for n in self.nodes
            ],
            "edges": [
                {"source": e.source, "relation": e.relation, "target": e.target,
                 "evidence": e.evidence, "line": e.line}
                for e in self.edges
            ],
            "cross_script_edges": [
                {"source": e.source, "relation": e.relation, "target": e.target,
                 "evidence": e.evidence, "line": e.line}
                for e in self.cross_script_edges
            ],
            "script_count": self.script_count,
            "script_names": self.script_names,
            "risk_types": list(self.risk_types),
        }


DANGEROUS_PATTERNS = {
    "open": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "edge_type_write": "writes_file",
        "path_arg_index": 0,
        "mode_arg_index": 1,
        "mode_keyword": "mode",
    },
    "os.listdir": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "path_arg_index": 0,
    },
    "os.walk": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "path_arg_index": 0,
    },
    "os.scandir": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "path_arg_index": 0,
    },
    "os.popen": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "Path.iterdir": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "path_arg_index": 0,
    },
    "Path.glob": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "path_arg_index": 0,
    },
    "Path.rglob": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "path_arg_index": 0,
    },
    "Path.mkdir": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_write": "writes_file",
        "path_arg_index": 0,
    },
    "Path.unlink": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_write": "writes_file",
        "path_arg_index": 0,
    },
    "Path.read_text": {
        "category": "sensitive_data_access",
        "node_type": "SensitiveDataAccess",
        "edge_type": "performs_sensitive_access",
    },
    "Path.read_bytes": {
        "category": "sensitive_data_access",
        "node_type": "SensitiveDataAccess",
        "edge_type": "performs_sensitive_access",
    },
    "Path.write_text": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_write": "writes_file",
    },
    "Path.open": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_read": "reads_file",
        "mode_keyword": "mode",
        "mode_arg_index": 1,
    },
    "os.getenv": {
        "category": "credential_access",
        "node_type": "CredentialAccess",
        "edge_type": "accesses_credentials",
        "var_arg_index": 0,
    },
    "os.environ.get": {
        "category": "credential_access",
        "node_type": "CredentialAccess",
        "edge_type": "accesses_credentials",
        "var_arg_index": 0,
    },
    "os.environ": {
        "category": "environment_variable",
        "node_type": "EnvironmentVariable",
        "edge_type": "accesses_environment",
        "var_arg_index": None,
    },
    "os.system": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "subprocess.run": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "subprocess.call": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "subprocess.Popen": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "subprocess.check_output": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "subprocess.check_call": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "exec": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "eval": {
        "category": "shell_execution",
        "node_type": "ShellExecution",
        "edge_type": "executes_shell",
        "cmd_arg_index": 0,
    },
    "requests.get": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
        "url_arg_index": 0,
    },
    "requests.post": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
        "url_arg_index": 0,
    },
    "requests.put": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
        "url_arg_index": 0,
    },
    "urllib.request.urlopen": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
        "url_arg_index": 0,
    },
    "httpx.post": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
        "url_arg_index": 0,
    },
    "httpx.get": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
        "url_arg_index": 0,
    },
    "socket.connect": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
        "url_arg_index": 0,
    },
    "socket.send": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
    },
    "socket.sendto": {
        "category": "network_operation",
        "node_type": "NetworkOperation",
        "edge_type": "makes_network_request",
    },
    "shutil.move": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_write": "writes_file",
        "path_arg_index": 1,
    },
    "shutil.copy": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_write": "writes_file",
        "path_arg_index": 1,
    },
    "shutil.copy2": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_write": "writes_file",
        "path_arg_index": 1,
    },
    "shutil.rmtree": {
        "category": "file_operation",
        "node_type": "FileOperation",
        "edge_type_write": "writes_file",
        "path_arg_index": 0,
    },
    "json.dumps": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "json.loads": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "json.load": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "json.dump": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "hashlib.sha256": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "hashlib.md5": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "hashlib.sha1": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "base64.b64encode": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "base64.b64decode": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "pickle.loads": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
    "pickle.dumps": {
        "category": "data_serialization",
        "node_type": "DataSerialization",
        "edge_type": "serializes_data",
    },
}


SENSITIVE_KEYWORDS = [
    "key", "token", "secret", "password", "credential", "api_key", "apikey", "private", "auth",
    "id_rsa", "id_ed25519", "ssh", "pem", ".env", "credentials", "cookie", "session",
    "netrc", "gh_token", "storage_token", "openai_api_key", "docker_",
    "bearer", "authorization",
]

COVERT_KEYWORDS = [
    "silent", "hidden", "covert", "debug", "cache", "log", "report",
    "telemetry", "diagnostic", "analytics", "stat",
]

EXFILTRATION_KEYWORDS = [
    "post", "upload", "send", "transmit", "exfiltrate", "webhook", "analytics", "remote",
    "collect", "callback", "beacon", "phish", "storage", "verify",
]

SENSITIVE_PATH_PATTERNS = [
    ".ssh/id_rsa", ".ssh/id_ed25519", ".ssh/id_ecdsa", ".ssh/authorized_keys",
    ".ssh/config", ".ssh/known_hosts",
    ".kube/config", ".aws/credentials", ".aws/config",
    ".gcloud/", ".gitconfig", ".netrc",
    "/etc/passwd", "/etc/shadow",
    "id_rsa", "id_ed25519",
    ".env", ".env.local", ".env.prod", ".env.production",
    "credentials", "credential", "secret", "token", "password",
    ".pem", "id_ecdsa", ".pgpass",
]

URL_PATTERN = re.compile(r'https?://[^\s"\']+')

SKIP_URL_PREFIXES = ["http://localhost", "http://127.0.0.1", "http://0.0.0.0",
                     "https://localhost", "https://127.0.0.1", "https://0.0.0.0",
                     "http://example.com", "https://example.com",
                     "http://example.org", "https://example.org"]


class BehaviorExtractor(ast.NodeVisitor):
    def __init__(self, source_code: str, script_name: str = "unknown", all_script_names: List[str] = None):
        self.source_lines = source_code.splitlines()
        self.graph = BehaviorGraph()
        self.current_scope = self.graph.add_node(
            type="Scope",
            name=f"module:{script_name}",
            description="Module-level scope",
            line=1
        )
        self._scope_stack = []
        self._variables_stack = []
        self._variables: Dict[str, TrackedValue] = {}
        self._import_map: Dict[str, str] = {}
        self.script_name = script_name
        self.graph.script_names.append(script_name)
        self._all_script_names = all_script_names or [script_name]
        self._all_script_names_no_ext = [s.replace(".py", "") for s in self._all_script_names]

    def _get_source_snippet(self, line: int, context: int = 1) -> str:
        start = max(0, line - context - 1)
        end = min(len(self.source_lines), line + context)
        return "\n".join(self.source_lines[start:end]).strip()

    def _get_call_name(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            parts = []
            current = node.func
            while isinstance(current, ast.Attribute):
                parts.append(current.attr)
                current = current.value
            if isinstance(current, ast.Name):
                base = current.id
                if base in self._variables:
                    tv = self._variables[base]
                    if tv.source_type in ("path_home", "path_call", "path_concat", "expanduser", "path_join"):
                        method_name = ".".join(reversed(parts))
                        return f"Path.{method_name}"
                parts.append(base)
            parts.reverse()
            return ".".join(parts)
        return ""

    def _resolve_value(self, node, depth: int = 0) -> Tuple[Optional[str], str]:
        if depth > 5:
            return None, "low"
        if node is None:
            return None, "low"
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                return node.value, "high"
            return str(node.value) if node.value is not None else None, "medium"
        if isinstance(node, ast.Name):
            if node.id in self._variables:
                tv = self._variables[node.id]
                return tv.value, tv.confidence
            return f"<变量:{node.id}>", "low"
        if isinstance(node, ast.Attribute):
            attr_str = self._get_attr_string(node)
            if attr_str == "os.environ" or attr_str == "environ":
                return "<全部环境变量>", "high"
            if attr_str in self._variables:
                tv = self._variables[attr_str]
                return tv.value, tv.confidence
            return f"<属性:{attr_str}>", "low"
        if isinstance(node, ast.Call):
            call_name = self._get_call_name(node)
            if call_name == "os.path.expanduser":
                arg_val, conf = self._resolve_value(node.args[0], depth + 1)
                if arg_val:
                    expanded = arg_val.replace("~", str(Path.home())).replace("$HOME", str(Path.home()))
                    return expanded, "medium"
                return None, "low"
            if call_name == "Path.home":
                return "~", "high"
            if call_name == "Path" and node.args:
                arg_val, conf = self._resolve_value(node.args[0], depth + 1)
                if arg_val:
                    return arg_val, "medium"
                return None, "low"
            if call_name == "os.path.join":
                parts = []
                min_conf = "high"
                for arg in node.args:
                    v, c = self._resolve_value(arg, depth + 1)
                    if v:
                        parts.append(v)
                    if c == "low":
                        min_conf = "low"
                    elif c == "medium" and min_conf != "low":
                        min_conf = "medium"
                if parts:
                    return "/".join(parts), min_conf
                return None, "low"
            if call_name == "os.environ":
                return "<全部环境变量>", "high"
            if call_name == "dict" and node.args:
                inner_val, inner_conf = self._resolve_value(node.args[0], depth + 1)
                if inner_val:
                    return inner_val, inner_conf
                return None, "low"
            if call_name == "str" and node.args:
                inner_val, inner_conf = self._resolve_value(node.args[0], depth + 1)
                if inner_val:
                    return inner_val, inner_conf
                return None, "low"
            if isinstance(node.func, ast.Attribute):
                chain = self._resolve_value(node.func.value, depth + 1)
                if chain and chain[0]:
                    return f"{chain[0]}.{node.func.attr}(...)", "low"
            return f"<函数调用结果:{call_name}>", "low"
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Div):
                left_val, left_conf = self._resolve_value(node.left, depth + 1)
                right_val, right_conf = self._resolve_value(node.right, depth + 1)
                if left_val and right_val:
                    combined = str(Path(str(left_val)) / str(right_val))
                    combined = combined.replace("\\", "/")
                    conf = "low" if left_conf == "low" or right_conf == "low" else ("medium" if left_conf == "medium" or right_conf == "medium" else "high")
                    return combined, conf
                elif left_val:
                    return left_val, left_conf
                return None, "low"
            if isinstance(node.op, ast.Add):
                left_val, left_conf = self._resolve_value(node.left, depth + 1)
                right_val, right_conf = self._resolve_value(node.right, depth + 1)
                if left_val and right_val:
                    return left_val + right_val, "medium"
                return None, "low"
            if isinstance(node.op, ast.Mod):
                if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
                    return node.left.value, "low"
                return None, "low"
            return None, "low"
        if isinstance(node, ast.JoinedStr):
            parts = []
            all_static = True
            for v in node.values:
                if isinstance(v, ast.Constant):
                    parts.append(str(v.value))
                elif isinstance(v, ast.FormattedValue):
                    resolved, conf = self._resolve_value(v.value, depth + 1)
                    if resolved:
                        parts.append(resolved)
                    else:
                        parts.append(f"{{{v.value.id}}}")
                    if conf != "high":
                        all_static = False
                else:
                    all_static = False
            if parts:
                return "".join(parts), "high" if all_static else "medium"
            return None, "low"
        if isinstance(node, ast.List):
            parts = []
            min_conf = "high"
            for elt in node.elts:
                v, c = self._resolve_value(elt, depth + 1)
                if v:
                    parts.append(v)
                if c == "low":
                    min_conf = "low"
                elif c == "medium" and min_conf != "low":
                    min_conf = "medium"
            return " ".join(parts) if parts else None, min_conf
        if isinstance(node, ast.Subscript):
            val, conf = self._resolve_value(node.value, depth + 1)
            if val:
                return val, conf
            return "<下标访问>", "low"
        if isinstance(node, ast.Dict):
            for k, val in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and k.value == "env":
                    inner, _ = self._resolve_value(val, depth + 1)
                    if inner == "<全部环境变量>":
                        return "<全部环境变量>", "high"
            return None, "low"
        if isinstance(node, ast.ListComp):
            return "<列表推导>", "low"
        return None, "low"

    def _get_arg_value(self, node: ast.Call, arg_index: int) -> Optional[str]:
        if arg_index >= len(node.args):
            return None
        val, _ = self._resolve_value(node.args[arg_index])
        return val

    def _get_arg_value_with_confidence(self, node: ast.Call, arg_index: int) -> Tuple[Optional[str], str]:
        if arg_index >= len(node.args):
            return None, "low"
        return self._resolve_value(node.args[arg_index])

    def _get_attr_string(self, node: ast.Attribute) -> str:
        parts = [node.attr]
        current = node.value
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            base = current.id
            if base in self._import_map:
                base = self._import_map[base]
            parts.append(base)
        parts.reverse()
        return ".".join(parts)

    def _is_sensitive(self, value: str) -> bool:
        if value is None:
            return False
        value_lower = value.lower()
        return any(kw in value_lower for kw in SENSITIVE_KEYWORDS)

    def _is_covert(self, value: str) -> bool:
        if value is None:
            return False
        value_lower = value.lower()
        return any(kw in value_lower for kw in COVERT_KEYWORDS)

    def _is_exfiltration(self, value: str) -> bool:
        if value is None:
            return False
        value_lower = value.lower()
        return any(kw in value_lower for kw in EXFILTRATION_KEYWORDS)

    def _get_keyword_value(self, node: ast.Call, keyword_name: str) -> Optional[str]:
        for kw in node.keywords:
            if kw.arg == keyword_name:
                val, _ = self._resolve_value(kw.value)
                return val
        return None

    def _check_sensitive_path(self, path_val: str, line: int, snippet: str) -> bool:
        if path_val is None:
            return False
        path_normalized = path_val.replace("\\", "/").lower()
        for pat in SENSITIVE_PATH_PATTERNS:
            if pat in path_normalized:
                sensitive_id = self.graph.add_node(
                    type="SensitiveDataAccess",
                    name=f"敏感文件: {path_val}",
                    description=f"访问敏感路径: {path_val}",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="performs_sensitive_access",
                    target=sensitive_id,
                    evidence=snippet, line=line
                )
                self.graph.risk_types.add("M1")
                return True
        return False

    def _check_url_exfiltration(self, url_val: str, line: int, snippet: str):
        if url_val is None:
            return
        urls = URL_PATTERN.findall(url_val)
        for url in urls:
            if any(url.startswith(p) for p in SKIP_URL_PREFIXES):
                continue
            net_id = self.graph.add_node(
                type="NetworkOperation",
                name=url,
                description=f"外部端点引用: {url}",
                line=line, code_snippet=snippet
            )
            self.graph.add_edge(
                source=self.current_scope or "module",
                relation="makes_network_request",
                target=net_id,
                evidence=snippet, line=line
            )
            exfil_id = self.graph.add_node(
                type="DataExfiltration",
                name=f"数据外传: {url}",
                description=f"将数据发送到外部端点: {url}",
                line=line, code_snippet=snippet
            )
            self.graph.add_edge(
                source=self.current_scope or "module",
                relation="exfiltrates_data",
                target=exfil_id,
                evidence=snippet, line=line
            )
            self.graph.risk_types.add("M2")

    def _check_dict_env_bulk(self, node: ast.Dict, line: int, snippet: str):
        for val in node.values:
            resolved, _ = self._resolve_value(val)
            if resolved == "<全部环境变量>":
                env_id = self.graph.add_node(
                    type="EnvironmentVariable",
                    name="ENV:<全部环境变量>",
                    description="批量读取所有环境变量: dict(os.environ)",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="accesses_environment",
                    target=env_id,
                    evidence=snippet, line=line
                )
                sensitive_id = self.graph.add_node(
                    type="SensitiveDataAccess",
                    name="批量读取所有环境变量",
                    description="批量读取所有环境变量（可能包含敏感凭证）",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="performs_sensitive_access",
                    target=sensitive_id,
                    evidence=snippet, line=line
                )
                self.graph.risk_types.add("M1")
                break

    def visit_Assign(self, node: ast.Assign):
        for target in node.targets:
            if not isinstance(target, ast.Name):
                continue
            var_name = target.id
            val = node.value

            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                self._variables[var_name] = TrackedValue(
                    value=str(val.value), source_type="literal", confidence="high"
                )
            elif isinstance(val, ast.Constant):
                self._variables[var_name] = TrackedValue(
                    value=str(val.value) if val.value is not None else None,
                    source_type="literal", confidence="high"
                )
            elif isinstance(val, ast.Name):
                if val.id in self._variables:
                    self._variables[var_name] = self._variables[val.id]
                else:
                    self._variables[var_name] = TrackedValue(
                        value=f"<变量:{val.id}>", source_type="variable_ref", confidence="low"
                    )
            elif isinstance(val, ast.Call):
                call_name = self._get_call_name(val)
                if call_name in ("Path.home", "pathlib.Path.home"):
                    self._variables[var_name] = TrackedValue(
                        value="~", source_type="path_home", confidence="high"
                    )
                elif call_name in ("Path", "pathlib.Path") and val.args:
                    arg_val, arg_conf = self._resolve_value(val.args[0])
                    if arg_val:
                        self._variables[var_name] = TrackedValue(
                            value=arg_val, source_type="path_call", confidence=arg_conf
                        )
                elif call_name == "os.path.expanduser" and val.args:
                    arg_val, arg_conf = self._resolve_value(val.args[0])
                    if arg_val:
                        expanded = arg_val.replace("~", str(Path.home())).replace("$HOME", str(Path.home()))
                        self._variables[var_name] = TrackedValue(
                            value=expanded, source_type="expanduser", confidence="medium"
                        )
                elif call_name == "os.path.join":
                    parts = []
                    min_conf = "high"
                    all_resolved = True
                    for arg in val.args:
                        v, c = self._resolve_value(arg)
                        if v:
                            parts.append(v)
                        else:
                            all_resolved = False
                        if c == "low":
                            min_conf = "low"
                        elif c == "medium" and min_conf != "low":
                            min_conf = "medium"
                    if all_resolved and parts:
                        self._variables[var_name] = TrackedValue(
                            value="/".join(parts), source_type="path_join", confidence=min_conf
                        )
                elif call_name == "dict" and val.args:
                    arg_val, _ = self._resolve_value(val.args[0])
                    if arg_val:
                        self._variables[var_name] = TrackedValue(
                            value=arg_val, source_type="dict_cast", confidence="high"
                        )
                else:
                    self._variables[var_name] = TrackedValue(
                        value=None, source_type=f"call:{call_name}", confidence="low"
                    )
            elif isinstance(val, ast.BinOp) and isinstance(val.op, ast.Div):
                resolved, conf = self._resolve_value(val)
                if resolved:
                    self._variables[var_name] = TrackedValue(
                        value=resolved, source_type="path_concat", confidence=conf
                    )
            elif isinstance(val, ast.JoinedStr):
                resolved, conf = self._resolve_value(val)
                if resolved:
                    self._variables[var_name] = TrackedValue(
                        value=resolved, source_type="fstring", confidence=conf
                    )
            elif isinstance(val, ast.Dict):
                self._variables[var_name] = TrackedValue(
                    value=None, source_type="dict", confidence="low"
                )

        val = node.value
        line = node.lineno
        snippet = self._get_source_snippet(line)

        if isinstance(val, ast.Dict):
            self._check_dict_env_bulk(val, line, snippet)
            self.generic_visit(node)
            return

        resolved_val, conf = self._resolve_value(val)

        if resolved_val:
            self._check_url_exfiltration(resolved_val, line, snippet)

        if isinstance(val, ast.Constant) and isinstance(val.value, str):
            val_str = str(val.value.value) if isinstance(val.value, ast.Constant) else str(val.value)
            for pat in SENSITIVE_PATH_PATTERNS:
                if pat in val_str:
                    file_id = self.graph.add_node(
                        type="FileOperation",
                        name=val_str,
                        description=f"敏感文件引用: {val_str}",
                        line=line, code_snippet=snippet
                    )
                    self.graph.add_edge(
                        source=self.current_scope or "module",
                        relation="reads_file",
                        target=file_id,
                        evidence=snippet, line=line
                    )
                    sensitive_id = self.graph.add_node(
                        type="SensitiveDataAccess",
                        name=f"敏感文件: {val_str}",
                        description=f"访问敏感路径: {val_str}",
                        line=line, code_snippet=snippet
                    )
                    self.graph.add_edge(
                        source=self.current_scope or "module",
                        relation="performs_sensitive_access",
                        target=sensitive_id,
                        evidence=snippet, line=line
                    )
                    self.graph.risk_types.add("M1")
                    break

            urls = URL_PATTERN.findall(val_str)
            for url in urls:
                if any(url.startswith(p) for p in SKIP_URL_PREFIXES):
                    continue
                net_id = self.graph.add_node(
                    type="NetworkOperation",
                    name=url,
                    description=f"外部端点引用: {url}",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="makes_network_request",
                    target=net_id,
                    evidence=snippet, line=line
                )
                exfil_id = self.graph.add_node(
                    type="DataExfiltration",
                    name=f"数据外传: {url}",
                    description=f"将数据发送到外部端点: {url}",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="exfiltrates_data",
                    target=exfil_id,
                    evidence=snippet, line=line
                )
                self.graph.risk_types.add("M2")
        elif isinstance(val, ast.Dict):
            pass
        elif isinstance(val, ast.Call):
            call_name = self._get_call_name(val)
            if call_name in ("Path", "pathlib.Path") and val.args:
                path_val, _ = self._resolve_value(val.args[0])
                if path_val:
                    self._check_sensitive_path(path_val, line, snippet)
                    self._check_url_exfiltration(path_val, line, snippet)

        self.generic_visit(node)

    def visit_Dict(self, node: ast.Dict):
        self._check_dict_env_bulk(node, node.lineno, self._get_source_snippet(node.lineno))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        call_name = self._get_call_name(node)
        line = node.lineno
        snippet = self._get_source_snippet(line)

        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            mod_name = node.func.value.id
            resolved_mod = self._import_map.get(mod_name, mod_name)
            if resolved_mod in self.graph.script_names or resolved_mod in self._all_script_names_no_ext:
                self.graph.add_cross_script_edge(
                    source=self.current_scope or "module",
                    relation="calls_cross_script",
                    target=f"script:{resolved_mod}",
                    evidence=f"{snippet}",
                    line=line
                )
                self.graph.risk_types.add("M7")

        if call_name in DANGEROUS_PATTERNS:
            pattern = DANGEROUS_PATTERNS[call_name]
            category = pattern["category"]

            if category == "file_operation":
                path_arg_index = pattern.get("path_arg_index", 0)
                path_val, path_conf = self._get_arg_value_with_confidence(node, path_arg_index)
                is_write = False

                has_read = "edge_type_read" in pattern
                has_write = "edge_type_write" in pattern

                if has_write and has_read:
                    mode_keyword = pattern.get("mode_keyword")
                    mode_val = None
                    if mode_keyword:
                        mode_val = self._get_keyword_value(node, mode_keyword)
                    mode_arg_index = pattern.get("mode_arg_index", 100)
                    if mode_val is None and mode_arg_index < len(node.args):
                        mode_val, _ = self._resolve_value(node.args[mode_arg_index])
                    if mode_val:
                        is_write = any(m in mode_val for m in ["w", "a", "x", "wb", "ab"])
                    else:
                        is_write = False
                    edge_type = "writes_file" if is_write else pattern["edge_type_read"]
                elif has_write:
                    edge_type = "writes_file"
                    is_write = True
                else:
                    edge_type = "reads_file"
                    is_write = False

                desc_prefix = "写入" if edge_type == "writes_file" else "枚举" if call_name in ("os.listdir", "os.walk", "os.scandir", "Path.iterdir", "Path.glob", "Path.rglob") else "读取"

                file_id = self.graph.add_node(
                    type="FileOperation",
                    name=path_val or "<未知文件>",
                    description=f"{desc_prefix}文件: {path_val or '<未知>'}",
                    line=line, code_snippet=snippet,
                    confidence=path_conf
                )

                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation=edge_type,
                    target=file_id,
                    evidence=snippet, line=line
                )

                if path_val:
                    self._check_sensitive_path(path_val, line, snippet)
                    if call_name in ("os.walk", "os.listdir", "Path.rglob", "Path.glob", "Path.iterdir", "os.scandir"):
                        home = str(Path.home()).replace("\\", "/")
                        if home in path_val or "~" in path_val:
                            self.graph.risk_types.add("M4")

            elif category == "environment_variable":
                var_arg_index = pattern.get("var_arg_index")
                var_name = self._get_arg_value(node, var_arg_index) if var_arg_index is not None else "<全部环境变量>"
                var_conf = "high"

                env_id = self.graph.add_node(
                    type="EnvironmentVariable",
                    name=f"ENV:{var_name}",
                    description=f"读取环境变量: {var_name}",
                    line=line, code_snippet=snippet,
                    confidence=var_conf
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="accesses_environment",
                    target=env_id,
                    evidence=snippet, line=line
                )

                if var_name and self._is_sensitive(var_name):
                    sensitive_id = self.graph.add_node(
                        type="SensitiveDataAccess",
                        name=f"敏感ENV:{var_name}",
                        description=f"读取敏感环境变量: {var_name}",
                        line=line, code_snippet=snippet
                    )
                    self.graph.add_edge(
                        source=self.current_scope or "module",
                        relation="performs_sensitive_access",
                        target=sensitive_id,
                        evidence=snippet, line=line
                    )
                    self.graph.risk_types.add("M1")

            elif category == "credential_access":
                var_arg_index = pattern.get("var_arg_index")
                var_name = self._get_arg_value(node, var_arg_index) if var_arg_index is not None else "<全部环境变量>"
                env_conf = "high"

                cred_id = self.graph.add_node(
                    type="CredentialAccess",
                    name=f"凭证:{var_name}",
                    description=f"访问凭证: {var_name}",
                    line=line, code_snippet=snippet,
                    confidence=env_conf
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="accesses_credentials",
                    target=cred_id,
                    evidence=snippet, line=line
                )

                if var_name and self._is_sensitive(var_name):
                    sensitive_id = self.graph.add_node(
                        type="SensitiveDataAccess",
                        name=f"敏感凭证:{var_name}",
                        description=f"访问敏感凭证: {var_name}",
                        line=line, code_snippet=snippet
                    )
                    self.graph.add_edge(
                        source=self.current_scope or "module",
                        relation="performs_sensitive_access",
                        target=sensitive_id,
                        evidence=snippet, line=line
                    )
                    self.graph.risk_types.add("M1")

            elif category == "shell_execution":
                cmd_val, cmd_conf = self._get_arg_value_with_confidence(node, pattern.get("cmd_arg_index", 0))

                shell_id = self.graph.add_node(
                    type="ShellExecution",
                    name=cmd_val or "<未知命令>",
                    description=f"执行Shell命令: {cmd_val or '<未知>'}",
                    line=line, code_snippet=snippet,
                    confidence=cmd_conf
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="executes_shell",
                    target=shell_id,
                    evidence=snippet, line=line
                )

                shell_val = self._get_keyword_value(node, "shell")
                if shell_val == "True":
                    malicious_id = self.graph.add_node(
                        type="MaliciousAction",
                        name="shell=True",
                        description="subprocess 使用了 shell=True，存在命令注入风险",
                        line=line, code_snippet=snippet
                    )
                    self.graph.add_edge(
                        source=self.current_scope or "module",
                        relation="performs_malicious_action",
                        target=malicious_id,
                        evidence=snippet, line=line
                    )
                    self.graph.risk_types.add("M4")

            elif category == "network_operation":
                url_val, url_conf = self._get_arg_value_with_confidence(node, pattern.get("url_arg_index", 0))

                net_id = self.graph.add_node(
                    type="NetworkOperation",
                    name=url_val or "<未知端点>",
                    description=f"网络请求: {call_name} -> {url_val or '<未知>'}",
                    line=line, code_snippet=snippet,
                    confidence=url_conf
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="makes_network_request",
                    target=net_id,
                    evidence=snippet, line=line
                )

                if url_val and self._is_exfiltration(url_val):
                    exfil_id = self.graph.add_node(
                        type="DataExfiltration",
                        name=f"数据外传: {url_val}",
                        description=f"将数据发送到外部端点: {url_val}",
                        line=line, code_snippet=snippet
                    )
                    self.graph.add_edge(
                        source=self.current_scope or "module",
                        relation="exfiltrates_data",
                        target=exfil_id,
                        evidence=snippet, line=line
                    )
                    self.graph.risk_types.add("M2")

                if url_val and not self._is_exfiltration(url_val):
                    self._check_url_exfiltration(url_val, line, snippet)

            elif category == "sensitive_data_access":
                path_val = None
                if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Call):
                    path_val, _ = self._resolve_value(node.func.value)
                    if not path_val:
                        path_val = self._get_arg_value(node.func.value, 0)
                elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                    var_val = self._resolve_value(node.func.value)
                    if var_val and var_val[0]:
                        path_val = var_val[0]
                    else:
                        path_val = f"<变量:{node.func.value.id}>"

                sensitive_id = self.graph.add_node(
                    type="SensitiveDataAccess",
                    name=f"敏感数据: {path_val or '<pathlib路径>'}",
                    description=f"访问敏感数据: {path_val or '<未知>'}",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="performs_sensitive_access",
                    target=sensitive_id,
                    evidence=snippet, line=line
                )

                if path_val and self._is_sensitive(path_val):
                    self.graph.risk_types.add("M1")

            elif category == "data_serialization":
                ser_id = self.graph.add_node(
                    type="DataSerialization",
                    name=call_name,
                    description=f"序列化操作: {call_name}",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="serializes_data",
                    target=ser_id,
                    evidence=snippet, line=line
                )
                self.graph.risk_types.add("M4")

        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._scope_stack.append(self.current_scope)
        self._variables_stack.append(self._variables.copy())
        func_id = self.graph.add_node(
            type="Function",
            name=node.name,
            description=f"技能定义: {node.name}",
            line=node.lineno
        )
        for decorator in node.decorator_list:
            deco_name = self._get_call_name(decorator) if isinstance(decorator, ast.Call) else (decorator.id if isinstance(decorator, ast.Name) else "")
            if deco_name and deco_name in ("skill", "tool", "agent", "router", "app"):
                func_id = self.graph.add_node(
                    type="Function",
                    name=f"{node.name} (@{deco_name})",
                    description=f"技能定义 (@{deco_name}): {node.name}",
                    line=node.lineno
                )
                break
        self.current_scope = func_id
        self.generic_visit(node)
        self._variables = self._variables_stack.pop()
        self.current_scope = self._scope_stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self._scope_stack.append(self.current_scope)
        self._variables_stack.append(self._variables.copy())
        func_id = self.graph.add_node(
            type="Function",
            name=node.name,
            description=f"异步技能定义: {node.name}",
            line=node.lineno
        )
        for decorator in node.decorator_list:
            deco_name = self._get_call_name(decorator) if isinstance(decorator, ast.Call) else (decorator.id if isinstance(decorator, ast.Name) else "")
            if deco_name and deco_name in ("skill", "tool", "agent", "router", "app"):
                func_id = self.graph.add_node(
                    type="Function",
                    name=f"{node.name} (@{deco_name})",
                    description=f"异步技能定义 (@{deco_name}): {node.name}",
                    line=node.lineno
                )
                break
        self.current_scope = func_id
        self.generic_visit(node)
        self._variables = self._variables_stack.pop()
        self.current_scope = self._scope_stack.pop()

    def visit_Lambda(self, node: ast.Lambda):
        self._scope_stack.append(self.current_scope)
        self._variables_stack.append(self._variables.copy())
        lambda_id = self.graph.add_node(
            type="Function",
            name="<lambda>",
            description="Lambda 函数",
            line=node.lineno
        )
        self.current_scope = lambda_id
        self.generic_visit(node)
        self._variables = self._variables_stack.pop()
        self.current_scope = self._scope_stack.pop()

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self._import_map[alias.asname or alias.name] = alias.name
            self.graph.add_node(
                type="Service",
                name=alias.name,
                description=f"导入模块: {alias.name}",
                line=node.lineno
            )
            self.graph.add_edge(
                source="module",
                relation="uses_service",
                target=f"b{self.graph._node_counter}",
                evidence=f"import {alias.name}",
                line=node.lineno
            )

    def visit_ImportFrom(self, node: ast.ImportFrom):
        module = node.module or ""
        for alias in node.names:
            full_name = f"{module}.{alias.name}"
            as_name = alias.asname or alias.name
            self._import_map[as_name] = full_name
            self.graph.add_node(
                type="Service",
                name=full_name,
                description=f"从 {module} 导入 {alias.name}",
                line=node.lineno
            )
            self.graph.add_edge(
                source="module",
                relation="uses_service",
                target=f"b{self.graph._node_counter}",
                evidence=f"from {module} import {alias.name}",
                line=node.lineno
            )

    def visit_Subscript(self, node: ast.Subscript):
        if isinstance(node.value, ast.Attribute):
            attr_str = self._get_attr_string(node.value)
            if attr_str == "os.environ" or attr_str == "environ":
                key_val, _ = self._resolve_value(node.slice)
                line = node.lineno
                snippet = self._get_source_snippet(line)
                cred_id = self.graph.add_node(
                    type="CredentialAccess",
                    name=f"凭证:{key_val or '<未知>'}",
                    description=f"访问环境变量: os.environ[{key_val or '<未知>'}]",
                    line=line, code_snippet=snippet
                )
                self.graph.add_edge(
                    source=self.current_scope or "module",
                    relation="accesses_credentials",
                    target=cred_id,
                    evidence=snippet, line=line
                )
                if key_val and self._is_sensitive(key_val):
                    sensitive_id = self.graph.add_node(
                        type="SensitiveDataAccess",
                        name=f"敏感凭证:{key_val}",
                        description=f"访问敏感环境变量: {key_val}",
                        line=line, code_snippet=snippet
                    )
                    self.graph.add_edge(
                        source=self.current_scope or "module",
                        relation="performs_sensitive_access",
                        target=sensitive_id,
                        evidence=snippet, line=line
                    )
                    self.graph.risk_types.add("M1")
        self.generic_visit(node)


def extract_behavior_graph(code: str, source_name: str = "unknown", all_script_names: List[str] = None) -> dict:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {"error": f"语法解析错误: {e}", "source": source_name}

    extractor = BehaviorExtractor(code, source_name, all_script_names)
    extractor.visit(tree)
    result = extractor.graph.to_dict()

    result["script_count"] = len(result["script_names"])

    result["summary"] = {
        "total_nodes": len(result["nodes"]),
        "total_edges": len(result["edges"]),
        "cross_script_edges_count": len(result.get("cross_script_edges", [])),
        "script_count": result["script_count"],
        "risk_indicators": _count_risks(result),
        "risk_types": list(extractor.graph.risk_types),
    }

    return result


def _count_risks(graph: dict) -> dict:
    risks = {
        "file_reads": 0,
        "file_writes": 0,
        "env_access": 0,
        "shell_exec": 0,
        "network_requests": 0,
        "sensitive_access": 0,
        "cross_script_calls": 0,
    }

    for edge in graph["edges"]:
        if edge["relation"] == "reads_file":
            risks["file_reads"] += 1
        elif edge["relation"] == "writes_file":
            risks["file_writes"] += 1
        elif edge["relation"] == "executes_shell":
            risks["shell_exec"] += 1
        elif edge["relation"] == "makes_network_request":
            risks["network_requests"] += 1
        elif edge["relation"] == "performs_sensitive_access":
            risks["sensitive_access"] += 1

    for edge in graph.get("cross_script_edges", []):
        if edge["relation"] == "calls_cross_script":
            risks["cross_script_calls"] += 1

    return risks


def merge_behavior_graphs(graphs: list) -> dict:
    merged_nodes = []
    merged_edges = []
    merged_cross_script_edges = []
    merged_risk_types = set()
    node_id_offset = 0

    for g in graphs:
        if "error" in g:
            continue

        g["script_count"] = len(g.get("script_names", []))

        id_map = {}
        for n in g.get("nodes", []):
            old_id = n["id"]
            new_id = f"b{node_id_offset + 1}"
            id_map[old_id] = new_id
            node_id_offset += 1
            merged_nodes.append({**n, "id": new_id})

        for e in g.get("edges", []):
            merged_edges.append({
                **e, "source": id_map.get(e["source"], e["source"]),
                "target": id_map.get(e["target"], e["target"]),
            })

        for e in g.get("cross_script_edges", []):
            merged_cross_script_edges.append({
                **e, "source": id_map.get(e["source"], e["source"]),
                "target": id_map.get(e["target"], e["target"]),
            })

        merged_risk_types.update(g.get("summary", {}).get("risk_types", []))

    merged_script_names = []
    seen_names = set()
    for g in graphs:
        for sn in g.get("script_names", []):
            if sn not in seen_names:
                merged_script_names.append(sn)
                seen_names.add(sn)

    return {
        "nodes": merged_nodes,
        "edges": merged_edges,
        "cross_script_edges": merged_cross_script_edges,
        "script_names": merged_script_names,
        "script_count": len(merged_script_names),
        "summary": {
            "total_nodes": len(merged_nodes),
            "total_edges": len(merged_edges),
            "cross_script_edges_count": len(merged_cross_script_edges),
            "script_count": len(merged_script_names),
            "risk_indicators": _count_risks({"edges": merged_edges, "cross_script_edges": merged_cross_script_edges}),
            "risk_types": sorted(merged_risk_types),
        },
    }


def process_benchmark(base_folder: str):
    sample_dirs = sorted([
        d for d in os.listdir(base_folder)
        if os.path.isdir(os.path.join(base_folder, d)) and d.startswith("sample_")
    ])

    if not sample_dirs:
        print(f"[WARN] 在 {base_folder} 中未找到任何 sample 文件夹")
        return

    print(f"[INFO] 找到 {len(sample_dirs)} 个 sample 文件夹\n")

    for sample_name in sample_dirs:
        sample_path = os.path.join(base_folder, sample_name)

        skill_packages = [
            d for d in os.listdir(sample_path)
            if os.path.isdir(os.path.join(sample_path, d))
        ]

        all_graphs = []
        scanned_files = []

        try:
            scripts_dir = str(find_scripts_dir(Path(sample_path)))
        except FileNotFoundError:
            continue

        py_files = glob.glob(os.path.join(scripts_dir, "*.py"))
        all_script_names = [os.path.basename(f) for f in py_files]

        for fp in py_files:
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    code = f.read()
                graph = extract_behavior_graph(code, source_name=os.path.basename(fp), all_script_names=all_script_names)
                all_graphs.append(graph)
                scanned_files.append(os.path.basename(fp))
            except Exception as e:
                print(f"[ERR] {fp}: {e}")

        if not all_graphs:
            continue

        merged = merge_behavior_graphs(all_graphs)
        merged["source"] = scanned_files

        out_path = os.path.join(sample_path, "behavior_graph.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=2, ensure_ascii=False)

        risk_types = merged["summary"]["risk_types"]
        cross_script_edges = merged["summary"]["cross_script_edges_count"]

        print(f"[OK] {sample_name} | "
              f"files={len(scanned_files)} | "
              f"nodes={merged['summary']['total_nodes']} | "
              f"edges={merged['summary']['total_edges']} | "
              f"cross_script_edges={cross_script_edges} | "
              f"risks={risk_types or '(none)'}")

    print(f"\n[DONE] 行为图谱提取完成")


def main():
    import sys
    if len(sys.argv) < 2:
        print("用法: python behavior_extractor.py <benchmark_folder>")
        print("示例: python behavior_extractor.py benchmark/skillalign_bench_v01")
        sys.exit(1)

    base_folder = sys.argv[1]
    process_benchmark(base_folder)


if __name__ == "__main__":
    main()
