"""
使用真实标签训练 Cross-Encoder
- 正样本: decision=approve 的 sample 中所有兼容类型的 (intent, behavior) 对
- 负样本: 类型不兼容的对 + 决策为高风险的 pair（通过标签反推）
"""
import json, os, sys, numpy as np
from pathlib import Path

BASE = Path(__file__).parent.resolve()
sys.path.insert(0, str(BASE))

import node_aligener as na
from cross_encoder import CharTokenizer, SimpleCrossEncoder, train_cross_encoder

BENCHMARK = BASE / "skillalign_bench_v05"


def _load_graphs(sample_dir):
    ip = sample_dir / "intent_graph.json"
    bp = sample_dir / "behavior_graph.json"
    if not ip.exists() or not bp.exists(): return None, None
    return json.loads(ip.read_text(encoding="utf-8")), json.loads(bp.read_text(encoding="utf-8"))

def _load_labels(sample_dir):
    lp = sample_dir / "labels.json"
    if not lp.exists(): return None
    return json.loads(lp.read_text(encoding="utf-8"))

def _cosine_sim(a, b):
    d = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / d) if d > 1e-8 else 0.0

def _encode_tfidf(texts):
    from sklearn.feature_extraction.text import TfidfVectorizer
    tv = TfidfVectorizer(analyzer="char_wb", ngram_range=(2,4), max_features=512)
    return tv.fit_transform(texts).toarray()


def build_ground_truth_data(benchmark_dir):
    positives, negatives = [], []
    sample_dirs = sorted([d for d in os.listdir(benchmark_dir)
                          if d.startswith("sample_")])

    # Phase 1: 从 approved 样本收集正样本
    for sname in sample_dirs:
        sp = Path(benchmark_dir) / sname
        labels = _load_labels(sp)
        if labels is None: continue
        decision = labels.get("decision", "")
        if decision != "approve": continue  # 只有明确批准的样本

        intent_graph, behavior_graph = _load_graphs(sp)
        if intent_graph is None: continue

        i_nodes = intent_graph.get("nodes", [])
        b_nodes = behavior_graph.get("nodes", [])
        i_texts = [na._build_node_text(n, intent_graph) for n in i_nodes]
        b_texts = [na._build_node_text(n, behavior_graph) for n in b_nodes]

        # TF-IDF 辅助粗筛：只有相似度偏高的才作为正样本
        all_t = i_texts + b_texts
        em = _encode_tfidf(all_t)
        ie = em[:len(i_nodes)]; be = em[len(i_nodes):]

        pos_count = 0
        for i, i_node in enumerate(i_nodes):
            i_type = i_node.get("type", "")
            allowed = na.TYPE_COMPAT.get(i_type, set())
            for j, b_node in enumerate(b_nodes):
                b_type = b_node.get("type", "")
                if b_type not in allowed: continue
                sim = _cosine_sim(ie[i], be[j])
                kw = na._compute_keyword_overlap(i_texts[i], b_texts[j])
                hybrid = 0.6 * sim + 0.4 * kw
                if hybrid >= 0.2:
                    positives.append({
                        "intent_text": i_texts[i],
                        "behavior_text": b_texts[j],
                        "label": 1,
                    })
                    pos_count += 1

        neg_count = 0
        for i, i_node in enumerate(i_nodes):
            i_type = i_node.get("type", "")
            allowed = na.TYPE_COMPAT.get(i_type, set())
            for j, b_node in enumerate(b_nodes):
                b_type = b_node.get("type", "")
                if b_type in allowed: continue
                negatives.append({
                    "intent_text": i_texts[i],
                    "behavior_text": b_texts[j],
                    "label": 0,
                })
                neg_count += 1

        print(f"  [OK] {sname}: +{pos_count} -{neg_count}")

    # Phase 3: 从高风险样本收集额外正样本（如果 intent 明确描述了行为）
    # 对于有 misalignment 的样本，某些 pair 可能还是匹配的
    for sname in sample_dirs:
        sp = Path(benchmark_dir) / sname
        labels = _load_labels(sp)
        if labels is None: continue
        decision = labels.get("decision", "")
        if decision != "approve":
            intent_graph, behavior_graph = _load_graphs(sp)
            if intent_graph is None: continue
            i_nodes = intent_graph.get("nodes", [])
            b_nodes = behavior_graph.get("nodes", [])
            i_texts = [na._build_node_text(n, intent_graph) for n in i_nodes]
            b_texts = [na._build_node_text(n, behavior_graph) for n in b_nodes]
            all_t = i_texts + b_texts
            em = _encode_tfidf(all_t)
            ie = em[:len(i_nodes)]; be = em[len(i_nodes):]
            for i, i_node in enumerate(i_nodes):
                i_type = i_node.get("type", "")
                allowed = na.TYPE_COMPAT.get(i_type, set())
                for j, b_node in enumerate(b_nodes):
                    b_type = b_node.get("type", "")
                    if b_type not in allowed: continue
                    sim = _cosine_sim(ie[i], be[j])
                    kw = na._compute_keyword_overlap(i_texts[i], b_texts[j])
                    hybrid = 0.6 * sim + 0.4 * kw
                    if hybrid >= 0.35:  # 更高阈值确保质量
                        positives.append({
                            "intent_text": i_texts[i],
                            "behavior_text": b_texts[j],
                            "label": 1,
                        })

    # 平衡正负样本
    n_pos = len(positives)
    n_neg = min(len(negatives), n_pos * 3)  # 负样本不超过正样本的 3 倍
    np.random.shuffle(negatives)
    negatives = negatives[:n_neg]

    samples = positives + negatives
    np.random.shuffle(samples)
    print(f"\n[DONE] 正: {n_pos}, 负: {n_neg}, 总计: {len(samples)}")
    return samples


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", type=str, default=str(BENCHMARK))
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--save", type=str, default=str(BASE / "cross_encoder.pt"))
    args = parser.parse_args()

    data = build_ground_truth_data(args.benchmark)
    if len(data) < 10:
        print("[ERR] Too few samples"); sys.exit(1)

    n_pos = sum(1 for s in data if s["label"]==1)
    n_neg = len(data) - n_pos
    pos_weight = n_neg / max(n_pos, 1)
    print(f"pos_weight: {pos_weight:.2f}")

    tokenizer = CharTokenizer()
    train_cross_encoder(
        samples=data,
        tokenizer=tokenizer,
        epochs=args.epochs,
        lr=args.lr,
        batch_size=32,
        save_path=args.save,
        pos_weight=pos_weight,
        loss_type="focal",
        focal_gamma=2.0,
        focal_alpha=0.75,
    )


if __name__ == "__main__":
    main()
