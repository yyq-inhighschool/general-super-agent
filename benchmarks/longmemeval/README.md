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

## 阶段②结论（2026-01-01，50 题 × 3 臂）

```
150 次调用 · 1189s · 148/150 有答案
输出 out/lm_base_gsa4000_gsa12000_1798802628.json

臂            答对*     关键词覆盖   发送 tokens   vs base
base          38/50 = 76%    81%      977,553      —
gsa@12000     31/50 = 62%    66%      551,261      −44% tok / −14pp
gsa@4000      26/50 = 52%    55%      144,673      −85% tok / −24pp

* 粗口径：归一化子串 + 关键词覆盖 ≥50%。
  官方 `evaluate_qa.py` 用 GPT-4 当 judge，**口径不同，这组数不能与 billion-context 横比**。
```

**判定：预算太紧 + 结构问题，两者都成立**
- `4000 → 12000` 答对 **+10pp** → 放宽预算有用 → **4000 太狠**
- `12000 → base` 仍差 **14pp** → 放宽也补不回来 → **折叠方向 / 缺 recall 是结构问题**

**曲线本身是证据**：压缩率 ↑ → tokens ↓ → 答对 ↓ —— **没有免费的午餐**，
省的 token 是用准确率换的，正是《机制评估》「内核未交付」的量化形态。

## 过程中修掉的两个自伤 bug

| bug | 症状 | 修法 |
|---|---|---|
| `base` 改名 `base_url` 后调用处没跟 | 150 条全 `NameError`、0 秒完成 | 调用处改名 |
| **`ask()` 一次都不重试** | 136/150 撞 `NameResolutionError`（DNS 瞬断） | 加 4 次重试 + 指数退避 |

**这正是《机制评估》三条改判条件里的第 3 条（非编号真实任务集）的开工。**
