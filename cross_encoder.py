"""
小型 Cross-Encoder：[CLS] intent [SEP] behavior [SEP] → 匹配分数
2 层 Transformer, 4 头注意力, 128 维, 残差 + LayerNorm

使用 PyTorch 2.12 F.scaled_dot_product_attention（Flash Attention 兼容）
"""

import os
import json
import re
import warnings
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

warnings.filterwarnings("ignore", message="enable_nested_tensor")

# ============================================================
# 字符级 Tokenizer（跨中英文统一覆盖）
# ============================================================
CHARS = (
    [chr(i) for i in range(32, 127)] +           # ASCII 可打印
    [chr(i) for i in range(0x4e00, 0x9fff)] +     # 基本中文字符
    ["\n", "\t", "\r"]                            # 常用空白
)
CHAR_SET = sorted(set(CHARS))
VOCAB_SIZE = len(CHAR_SET) + 4  # +4 特殊 token

class CharTokenizer:
    PAD, CLS, SEP, UNK = 0, 1, 2, 3

    def __init__(self):
        self.itos = {0: "[PAD]", 1: "[CLS]", 2: "[SEP]", 3: "[UNK]"}
        self.stoi = {"[PAD]": 0, "[CLS]": 1, "[SEP]": 2, "[UNK]": 3}
        for i, ch in enumerate(CHAR_SET):
            idx = i + 4
            self.itos[idx] = ch
            self.stoi[ch] = idx

    def encode_pair(self, intent_text: str, behavior_text: str, max_len: int = 128) -> list[int]:
        """编码一对文本 → token id 列表"""
        ids = [self.CLS]
        for ch in intent_text[:60]:
            ids.append(self.stoi.get(ch, self.UNK))
        ids.append(self.SEP)
        for ch in behavior_text[:60]:
            ids.append(self.stoi.get(ch, self.UNK))
        ids.append(self.SEP)
        if len(ids) > max_len:
            ids = ids[:max_len - 1] + [self.SEP]
        return ids

    def collate(self, batch: list[list[int]], max_len: int = 128) -> tuple[torch.Tensor, torch.Tensor]:
        """批次整理：padding → (input_ids, attention_mask)"""
        padded = []
        masks = []
        for ids in batch:
            n = len(ids)
            if n < max_len:
                ids = ids + [self.PAD] * (max_len - n)
                mask = [1] * n + [0] * (max_len - n)
            else:
                ids = ids[:max_len]
                mask = [1] * max_len
            padded.append(ids)
            masks.append(mask)
        return torch.tensor(padded, dtype=torch.long), torch.tensor(masks, dtype=torch.long)

# ============================================================
# 跨模态 Cross-Encoder
# ============================================================
def info_nce_loss(anchor: torch.Tensor, positive: torch.Tensor, negative: torch.Tensor, tau: float = 0.5) -> torch.Tensor:
    """
    InfoNCE loss for contrastive learning.
    anchor: (B, D) embeddings of intent nodes
    positive: (B, D) embeddings of matching behavior nodes  
    negative: (B, D) embeddings of non-matching behavior nodes
    """
    sim_pos = F.cosine_similarity(anchor, positive, dim=-1) / tau
    sim_neg = F.cosine_similarity(anchor, negative, dim=-1) / tau
    logits = torch.stack([sim_pos, sim_neg], dim=-1)  # (B, 2)
    labels = torch.zeros(anchor.shape[0], dtype=torch.long, device=anchor.device)
    return F.cross_entropy(logits, labels)


class SimpleCrossEncoder(nn.Module):
    def __init__(self, vocab_size: int = VOCAB_SIZE, d_model: int = 128,
                 nhead: int = 4, num_layers: int = 2, max_len: int = 128):
        super().__init__()
        self.d_model = d_model
        self.token_embed = nn.Embedding(vocab_size, d_model)
        self.pos_embed = nn.Embedding(max_len, d_model)
        self.dropout = nn.Dropout(0.15)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=d_model * 4,
            dropout=0.15,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.classifier = nn.Sequential(
            nn.Linear(d_model, d_model // 2),
            nn.GELU(),
            nn.Dropout(0.1),
            nn.Linear(d_model // 2, 1),
        )

    def forward(self, input_ids: torch.Tensor,
                attention_mask: torch.Tensor | None = None) -> torch.Tensor:
        B, S = input_ids.shape
        pos = torch.arange(S, device=input_ids.device).unsqueeze(0)
        x = self.token_embed(input_ids) * (self.d_model ** 0.5) + self.pos_embed(pos)
        x = self.dropout(x)

        if attention_mask is not None:
            key_padding_mask = ~attention_mask.bool()
            x = self.transformer(x, src_key_padding_mask=key_padding_mask)
        else:
            x = self.transformer(x)

        logits = self.classifier(x[:, 0])
        return torch.sigmoid(logits).squeeze(-1)

    def encode_cls(self, input_ids: torch.Tensor,
                    attention_mask: torch.Tensor | None = None) -> torch.Tensor:
        """返回 [CLS] token 的中间表示，用于对比学习"""
        B, S = input_ids.shape
        pos = torch.arange(S, device=input_ids.device).unsqueeze(0)
        x = self.token_embed(input_ids) * (self.d_model ** 0.5) + self.pos_embed(pos)
        x = self.dropout(x)
        if attention_mask is not None:
            key_padding_mask = ~attention_mask.bool()
            x = self.transformer(x, src_key_padding_mask=key_padding_mask)
        else:
            x = self.transformer(x)
        return x[:, 0]  # (B, d_model)

# ============================================================
# 损失函数
# ============================================================
def focal_loss(pred: torch.Tensor, target: torch.Tensor, gamma: float = 2.0, alpha: float = 0.75) -> torch.Tensor:
    """
    Focal Loss: 降低 easy 负样本的权重，聚焦 hard 样本
    FL(p_t) = -alpha_t * (1 - p_t)^gamma * log(p_t)
    """
    ce_loss = F.binary_cross_entropy(pred, target, reduction="none")
    p_t = pred * target + (1 - pred) * (1 - target)
    modulating = (1 - p_t) ** gamma
    alpha_t = torch.where(target > 0.5, alpha, 1.0 - alpha)
    return (alpha_t * modulating * ce_loss).mean()


def triplet_loss_bce(pred_pos: torch.Tensor, pred_neg: torch.Tensor, margin: float = 0.3) -> torch.Tensor:
    """
    Triplet-style BCE: 正样本得分应显著高于负样本
    loss = max(0, margin - (pred_pos - pred_neg))
    """
    diff = pred_pos - pred_neg
    loss = torch.clamp(margin - diff, min=0).mean()
    return loss


# ============================================================
# 训练
# ============================================================
def train_cross_encoder(
    samples: list[dict],
    tokenizer: CharTokenizer,
    epochs: int = 10,
    lr: float = 1e-3,
    batch_size: int = 32,
    save_path: str = "cross_encoder.pt",
    device: str = "cpu",
    pos_weight: float | None = None,
    loss_type: str = "bce",  # "bce", "focal"
    focal_gamma: float = 2.0,
    focal_alpha: float = 0.75,
):
    """
    参数:
        samples: [{"intent_text", "behavior_text", "label"(0/1)}, ...]
        pos_weight: 正样本权重
        loss_type: "bce" | "focal"
    """
    model = SimpleCrossEncoder().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-5)
    all_ids = [tokenizer.encode_pair(s["intent_text"], s["behavior_text"]) for s in samples]
    all_labels = torch.tensor([s["label"] for s in samples], dtype=torch.float32, device=device)

    n = len(all_ids)
    for epoch in range(1, epochs + 1):
        idx = np.random.permutation(n)
        total_loss = 0.0
        model.train()
        for start in range(0, n, batch_size):
            batch_idx = idx[start:start + batch_size]
            batch_ids = [all_ids[i] for i in batch_idx]
            input_ids, attn_mask = tokenizer.collate(batch_ids)
            input_ids, attn_mask = input_ids.to(device), attn_mask.to(device)

            pred = model(input_ids, attn_mask)

            if loss_type == "focal":
                loss = focal_loss(pred, all_labels[batch_idx], gamma=focal_gamma, alpha=focal_alpha)
            elif pos_weight is not None:
                weights = torch.where(all_labels[batch_idx] > 0.5, pos_weight, 1.0)
                loss = F.binary_cross_entropy(pred, all_labels[batch_idx], weight=weights)
            else:
                loss = F.binary_cross_entropy(pred, all_labels[batch_idx])

            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

            total_loss += loss.item() * len(batch_idx)

        avg_loss = total_loss / n
        # 训练集准确率
        model.eval()
        with torch.no_grad():
            all_pred = []
            for start in range(0, n, batch_size * 4):
                batch_ids = all_ids[start:start + batch_size * 4]
                input_ids, attn_mask = tokenizer.collate(batch_ids)
                input_ids, attn_mask = input_ids.to(device), attn_mask.to(device)
                all_pred.append(model(input_ids, attn_mask))
            preds = torch.cat(all_pred)
            acc = ((preds > 0.5) == (all_labels > 0.5)).float().mean().item()

        print(f"  Epoch {epoch:2d}/{epochs}  loss={avg_loss:.4f}  acc={acc:.4f}")

    torch.save({"model_state": model.state_dict(), "vocab_size": VOCAB_SIZE}, save_path)
    print(f"  [SAVED] {save_path}")
    return model


if __name__ == "__main__":
    tok = CharTokenizer()
    # quick test
    ids = tok.encode_pair("Action: read_file - 读取文件", "Function: read_content [code: open('f.txt')]")
    print(f"encode test: {len(ids)} tokens, first={ids[:5]}")

    model = SimpleCrossEncoder()
    input_ids, attn_mask = tok.collate([ids])
    out = model(input_ids, attn_mask)
    print(f"forward test: input shape={input_ids.shape}, output={out.item():.4f}")
    print("[OK] cross_encoder.py ready")
