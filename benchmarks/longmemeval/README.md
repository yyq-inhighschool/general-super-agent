# LongMemEval 适配器

对标 `ranxianglei/billion-context` 报的「1,500 条跨基准评估」中的 LongMemEval 部分。

## 数据（不入仓，可再生）

HuggingFace 直连不通，**用镜像**：

```bash
mkdir -p data && curl -sSL -o data/longmemeval_oracle.json \
  "https://hf-mirror.com/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_oracle.json"
```

| 文件 | 每题历史 | 500 题约耗 | 折算 |
|---|---|---|---|
| `longmemeval_oracle.json` | 只留证据会话 ~21K tok | 1,050 万 tok | ≈ ¥8.7（MiMo） |
| `longmemeval_s.json` | ~40 会话 115K tok | 5,750 万 tok | ≈ ¥47 |
| `longmemeval_m.json` | ~500 会话 | 更大 | 更贵 |

## 跑

```bash
export OPENAI_API_KEY=... OPENAI_BASE_URL=... OPENAI_MODEL=...
python3 run.py --limit 3 --arm both --provider openai   # 阶段①管道冒烟（≈¥0.12）
python3 run.py --limit 50 --arm both                    # 阶段②（≈¥1.7）
```

- `--arm both` = GSA 臂（`--budget 4000` 折叠）+ 基线臂（全历史）
- 出分用官方 `src/evaluation/evaluate_qa.py`（需另装依赖）

## 阶段①结论（2026-01-01，3 题）

```
6/6 有答案 · GSA 臂压缩生效 3/3（25068 → 2817，−89%）· 36 秒
⚠️ 但 GSA 臂 3 题错 2 —— 答「我没有这方面的信息」，基线全对
   根因：plan_fold 默认从最旧折（证据常在早期）+ 本路径未接 recall + budget 4000 偏紧
```

**这正是《机制评估》三条改判条件里的第 3 条（非编号真实任务集）的开工。**
