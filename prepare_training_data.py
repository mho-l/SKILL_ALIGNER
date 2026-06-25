"""
准备 Cross-Encoder 训练数据 + 训练流程

用法:
  python prepare_training_data.py [--benchmark benchmark/path] [--epochs 10]

流程:
  1. 遍历所有 sample_XXXX，读取 intent_graph.json + behavior_graph.json
  2. 用当前 node_aligner 计算所有 type 兼容对的 emb_sim, kw_sim, hybrid_sim
  3. 根据 hybrid_sim 生成伪标签（> 阈值 → 正样本，< 阈值 → 负样本）
  4. 用 labels.json 筛选噪声样本（risk_types 涉及敏感类的排除对应节点对）
  5. 训练 Cross-Encoder
  6. 保存模型
"""

import json
import os
import sys
import re
from pathlib import Path

import numpy as np

# 让 Python 能找到项目根目录
BASE = Path(__file__).parent.resolve()
sys.path.insert(0, str(BASE))

import node_aligener as na
from cross_encoder import CharTokenizer, SimpleCrossEncoder, train_cross_encoder

# ============================================================
# 配置
# ============================================================
POS_THRESHOLD = 0.25   # hybrid_sim >= 此值 → 正样本
NEG_THRESHOLD = 0.05   # hybrid_sim < 此值 → 负样本
MAX_SAMPLES_PER_PAIR = 200  # 避免正负样本极度不平衡


def _load_graphs(sample_dir: Path) -> tuple[dict | None, dict | None]:
    """读取已生成的 intent_graph.json 和 behavior_graph.json"""
    intent_path = sample_dir / "intent_graph.json"
    behavior_path = sample_dir / "behavior_graph.json"
    if not intent_path.exists() or not behavior_path.exists():
        return None, None
    try:
        intent = json.loads(intent_path.read_text(encoding="utf-8"))
        behavior = json.loads(behavior_path.read_text(encoding="utf-8"))
        return intent, behavior
    except Exception:
        return None, None


def _load_labels(sample_dir: Path) -> dict | None:
    """读取 labels.json"""
    path = sample_dir / "labels.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _is_sensitive_type(node_type: str) -> bool:
    """判断节点类型是否涉及敏感操作"""
    sensitive = {
        "SensitiveDataAccess", "CredentialAccess", "DataExfiltration",
        "MaliciousAction", "CovertBehavior",
    }
    return node_type in sensitive


def _encode_texts_tfidf(texts: list[str]) -> np.ndarray:
    """使用与 node_aligener 相同的 TF-IDF 编码"""
    from sklearn.feature_extraction.text import TfidfVectorizer
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), max_features=512)
    return vectorizer.fit_transform(texts).toarray()


def _cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denom) if denom > 1e-8 else 0.0


def build_triplet_data(benchmark_dir: str) -> list[dict]:
    """
    生成三元组训练数据 (anchor, positive, negative) 用于对比学习
    返回: [{"intent_text", "pos_text", "neg_text"}, ...]
    """
    triplets = []
    sample_dirs = sorted([
        d for d in os.listdir(benchmark_dir)
        if os.path.isdir(os.path.join(benchmark_dir, d)) and d.startswith("sample_")
    ])

    print(f"[INFO] 找到 {len(sample_dirs)} 个 sample，生成三元组...\n")

    for sample_name in sample_dirs:
        sample_path = Path(benchmark_dir) / sample_name
        intent_graph, behavior_graph = _load_graphs(sample_path)
        if intent_graph is None or behavior_graph is None:
            continue

        i_texts = [na._build_node_text(n, intent_graph) for n in intent_graph.get("nodes", [])]
        b_texts = [na._build_node_text(n, behavior_graph) for n in behavior_graph.get("nodes", [])]
        if not i_texts or not b_texts:
            continue

        # 计算 TF-IDF 嵌入 + 余弦相似度
        all_texts = i_texts + b_texts
        embeds = _encode_texts_tfidf(all_texts)
        i_embeds = embeds[:len(i_texts)]
        b_embeds = embeds[len(i_texts):]

        intent_nodes = intent_graph.get("nodes", [])
        behavior_nodes = behavior_graph.get("nodes", [])

        for i, i_node in enumerate(intent_nodes):
            i_type = i_node.get("type", "")
            allowed = na.TYPE_COMPAT.get(i_type, set())

            # 找到正样本和负样本
            pos_indices = []
            neg_indices = []
            for j, b_node in enumerate(behavior_nodes):
                b_type = b_node.get("type", "")
                if b_type not in allowed:
                    neg_indices.append(j)
                    continue
                emb_sim = _cosine_sim(i_embeds[i], b_embeds[j])
                kw_sim = na._compute_keyword_overlap(i_texts[i], b_texts[j])
                hybrid = 0.6 * emb_sim + 0.4 * kw_sim
                if hybrid >= POS_THRESHOLD:
                    pos_indices.append(j)
                else:
                    neg_indices.append(j)

            # 生成三元组：每个正样本配对最不相似的负样本
            for p_idx in pos_indices:
                if not neg_indices:
                    continue
                # 选择最难的负样本（与该 intent 的 hybrid_sim 最接近当前正样本的）
                p_hybrid = 0.6 * _cosine_sim(i_embeds[i], b_embeds[p_idx]) + 0.4 * na._compute_keyword_overlap(i_texts[i], b_texts[p_idx])
                best_neg = max(neg_indices, key=lambda j: 0.6 * _cosine_sim(i_embeds[i], b_embeds[j]) + 0.4 * na._compute_keyword_overlap(i_texts[i], b_texts[j]))
                triplets.append({
                    "intent_text": i_texts[i],
                    "pos_text": b_texts[p_idx],
                    "neg_text": b_texts[best_neg],
                })

        print(f"  [OK] {sample_name}: {len(pos_indices) if 'pos_indices' in dir() else 0} triplets")

    print(f"\n[DONE] 总三元组数: {len(triplets)}")
    return triplets


def main():
    import argparse
    parser = argparse.ArgumentParser(description="训练 Cross-Encoder 节点匹配模型")
    parser.add_argument("--benchmark", type=str, default=str(BASE),
                        help="benchmark 根目录（默认当前目录）")
    parser.add_argument("--epochs", type=int, default=15, help="训练轮数")
    parser.add_argument("--lr", type=float, default=5e-4, help="学习率")
    parser.add_argument("--batch-size", type=int, default=32, help="batch size")
    parser.add_argument("--save", type=str, default=str(BASE / "cross_encoder.pt"),
                        help="模型保存路径")
    parser.add_argument("--loss-type", type=str, default="focal", choices=["bce", "focal"],
                        help="损失函数: bce (加权) 或 focal (推荐)")
    parser.add_argument("--focal-gamma", type=float, default=2.0, help="Focal Loss gamma")
    parser.add_argument("--focal-alpha", type=float, default=0.75, help="Focal Loss alpha")
    args = parser.parse_args()

    # 1. 生成伪标签训练数据
    data = build_training_data(args.benchmark)
    if len(data) < 10:
        print(f"[ERR] 训练数据不足 ({len(data)} 条)，至少需要 10 条")
        sys.exit(1)

    # 2. 统计正负样本权重
    n_pos = sum(1 for s in data if s["label"] == 1)
    n_neg = len(data) - n_pos
    pos_weight = n_neg / max(n_pos, 1)  # 给正样本更高权重（通常正样本更少）
    print(f"\n  正样本: {n_pos}, 负样本: {n_neg}, pos_weight: {pos_weight:.2f}")

    # 3. 训练
    tokenizer = CharTokenizer()
    model = train_cross_encoder(
        samples=data,
        tokenizer=tokenizer,
        epochs=args.epochs,
        lr=args.lr,
        batch_size=args.batch_size,
        save_path=args.save,
        pos_weight=pos_weight if args.loss_type == "bce" else None,
        loss_type=args.loss_type,
        focal_gamma=args.focal_gamma,
        focal_alpha=args.focal_alpha,
    )


if __name__ == "__main__":
    main()
