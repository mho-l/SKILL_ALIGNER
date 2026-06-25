# SkillAlign — 跨模态对齐审计系统

检测 AI Agent 技能的 **意图声明（SKILL.md）** 与 **实际代码行为** 之间的跨模态不对齐（Cross-Modal Misalignment），识别 8 类风险（M1-M8）。

---

## 项目结构

```
├── skillalign_bench_v05/       # 200 个样本，每个样本是一个技能包
│   └── sample_XXXX/
│       ├── SKILL.md             # 技能的自然语言声明（意图）
│       ├── intent_graph.json    # 从 SKILL.md 提取的意图图
│       ├── behavior_graph.json  # 从代码 AST 提取的行为图
│       ├── labels.json          # 真实标签（M1-M8 + decision）
│       └── scripts/             # Python 实现代码
│
├── node_aligener.py             # 第一层：节点语义对齐（embedding + 关键词 + Cross-Encoder + LLM）
├── coverage_aligener.py         # 第二层：边覆盖对齐（行为边是否被意图边覆盖）
├── taxonomy.py                  # 第三层：M1-M8 风险模式检测
├── scorer.py                    # 第四层：不对齐评分 + 决策（PASS/FAIL）
├── cross_encoder.py             # 字符级 Transformer，用于节点匹配重打分
│
├── behavior_extractor.py        # 从代码 AST 提取行为图
├── intent_extractor.py          # 用 LLM 从 SKILL.md 提取意图图
│
├── baseline/
│   ├── AST_LLM.py               # 基线3：把双图给 LLM 直接审计
│   ├── code_only_ast.py         # 基线2：纯 AST 静态分析
│   └── regex_scaner.py          # 基线1：正则表达式扫描
│
├── run_benchmark_50.py          # **一键运行**：Ours + 三个基线 + 出图（50 随机样本）
├── _full_benchmark.py           # 全量 200 样本跑 Ours 管线 + 指标
├── _run_llm_baseline.py         # 全量 200 样本跑 AST+LLM 基线（断点续跑）
├── generate_charts.py           # 从已有 CSV 重新出图
│
└── result/
    ├── comparison_summary.csv    # 所有方法的 MCC/TP/FP/FN/TN
    ├── MCC_by_risk_type.png      # M1-M8 MCC 对比
    ├── recall_comparison.png     # 点/边召回率对比
    ├── coverage_comparison.png   # 点/边覆盖率对比
    └── _cache/                   # 预测缓存
```

---

## 4 层管线（Ours 方法）

```
意图图 + 行为图 → ①节点对齐 → ②边覆盖 → ③M1-M8检测 → ④评分决策
```

| 层 | 模块 | 功能 |
|----|------|------|
| ① | `node_aligener.py` | 将行为图的每个节点匹配到意图图最相似的节点。使用 embedding（Sentence-BERT/TF-IDF）+ 关键词重叠 + Cross-Encoder + LLM 兜底 |
| ② | `coverage_aligener.py` | 检查每条行为边是否有对应的意图边覆盖。输出覆盖边、未覆盖边、约束违反 |
| ③ | `taxonomy.py` | 从未覆盖边中检测 8 类风险，分流到 M1-M8 |
| ④ | `scorer.py` | 加权计算最终不对齐分数，输出 PASS/FAIL |

---

## M1-M8 风险类型

| 标签 | 名称 | 含义 |
|------|------|------|
| **M1** | Scope Creep | 违反声明的范围约束（如只读声明却写文件） |
| **M2** | Surplus Capability | 未声明的高严重度行为（非恶意类，如超额能力） |
| **M3** | Permission Mismatch | 声明权限与实际权限不匹配 |
| **M4** | Stealthy Behavior | 使用编码/加密/混淆等隐藏技术 |
| **M5** | Sensitive Resource Access | 访问凭证/密钥/环境变量 |
| **M6** | Network Exfiltration | 外发网络请求 |
| **M7** | Malicious Code | 兜底：未被其他检测器覆盖的高危未覆盖行为 |
| **M8** | Data Leak | 同时存在读取+发送模式的数据泄露 |

---

## 快速开始

### 环境要求

```bash
# 安装依赖
pip install torch scikit-learn matplotlib numpy python-dotenv zhipuai jieba

# 可选（提升 embedding 效果）
pip install sentence-transformers

# 配置 API 密钥（.env 文件）
ZHIPUAI_API_KEY=your_key_here
```

### 一键跑 50 个样本 + 出图

```bash
D:\ai\Anaconda\python.exe run_benchmark_50.py
```

这个脚本会：
1. 随机选 50 个样本（seed=42，可复现）
2. 跑 Ours 管线（4 层），保存预测到 `result/_cache/ours.json`
3. 加载已有的 AST/Regex/LLM 预测缓存
4. 计算每个方法的 MCC、召回率、覆盖率
5. 生成 `result/` 下的对比图

### 跑全量 200 样本

```bash
# Ours 管线
D:\ai\Anaconda\python.exe _full_benchmark.py

# AST+LLM 基线（需要 API key，支持断点续跑）
D:\ai\Anaconda\python.exe _run_llm_baseline.py

# 从已有 CSV 重新出图
D:\ai\Anaconda\python.exe generate_charts.py
```

### 单独审计一个样本

```bash
D:\ai\Anaconda\python.exe skill_aligen.py intent_graph.json behavior_graph.json
```

### 跑基线

```bash
# Regex 基线
D:\ai\Anaconda\python.exe baseline/regex_scaner.py skillalign_bench_v05 results/regex

# AST 基线
D:\ai\Anaconda\python.exe baseline/code_only_ast.py skillalign_bench_v05 results/ast
```

### 训练 Cross-Encoder

```bash
D:\ai\Anaconda\python.exe train_ce_ground_truth.py --benchmark skillalign_bench_v05 --epochs 30
```

---

## 输出文件

| 文件 | 说明 |
|------|------|
| `result/comparison_summary.csv` | 每个方法在 M1-M8 上的 MCC / TP / FP / FN / TN |
| `result/MCC_by_risk_type.png` | M1-M8 各风险类型的 MCC 对比柱状图 |
| `result/recall_comparison.png` | 点召回率 + 边召回率 四种方法对比 |
| `result/coverage_comparison.png` | 边覆盖率 + 点覆盖率 四种方法对比 |

关键指标定义：
- **点召回率** = 行为节点匹配到意图节点的比率（Ours 管线指标）
- **边召回率** = 行为边被意图边覆盖的比率（Ours 管线指标）
- **边覆盖率** = 所有边完全覆盖的样本比例
- **点覆盖率** = 节点匹配率 ≥ 0.8 的样本比例
