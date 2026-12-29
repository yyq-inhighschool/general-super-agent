# real50 预注册验证方案（2026-12-29）

> **状态：预注册，写于任何真实 API 调用之前。** 当前仓库仍是 0 条真实 API 数据（`cached_tokens` / `api_prompt_tokens` 全为 `MISSING`）。
> 本文件先冻结对照、指标与判定，再跑真实 key；跑完只按这里写的规则判，不事后挑指标。
> 配套：[`docs/THOUSAND_TURN_PROTOCOL.md`](THOUSAND_TURN_PROTOCOL.md)（协议 A.14 / A.15）与 [`experiments/README.md`](../experiments/README.md) 的 real50 准备清单。

## 1. 外部参考案例（不是 GSA 的成绩）

2026-12-29 一张外部 DSH 工作台截图（DeepSeek-V4.1-Flash High，1829 轮 / 21116 步）显示：

| 项 | 数值 |
|---|---|
| 总量 | 9285M tokens |
| 总价 | ¥356.77（综合约 0.0384 元/百万 token） |
| 输入 | 未命中 44.5M + 缓存命中 9221M（命中率 99.52%） |
| 输出 | 16.6M（按 token 占 0.18%） |
| 均值 | 每轮约 5.08M、每步约 0.44M；截图单轮 2M 约 ¥0.0794 |

这张图能说明的只有一件事：**高缓存命中 + Flash 档单价 + 低输出占比**可以把超长会话的单价压得很低。
它**不能证明 GSA**，也不得当作 GSA 的成绩引用；引用时只能写“外部参考案例（非本仓库实测）”。

两点必须一起说清：

- 便宜几乎全部来自 99.5% 的缓存命中，不是模型白送；命中率一旦掉到 90%，成本会成倍反噬。
- 输出按 token 只占 0.18%，但输出单价高（比缓存命中高约两个数量级），按钱粗估约占账单 **9%–15%**，不能当作可忽略项。

## 2. 三组对照（同模型、同价目表、同任务、同参数）

| 组 | 做法 | 作用 |
|---|---|---|
| B0 朴素基线 | 每轮把动态时间/轮次塞进 System，或频繁改工具表，不做前缀保护 | 展示“前缀不稳”的代价 |
| B1 稳定前缀全量 | 固定前缀、只追加历史，不裁剪 | 命中率上限参照；GSA 要打的靶子 |
| G GSA | 固定 A/B 只追加；动态 C/R 放尾部；`sent ≤ limit`；超限压缩；状态卡 + 冷日志回查；Guard 停发 | 验证压缩/重启/降级下仍守住前缀与有界 |

注意：G 组因为压缩会 `rebuild`，**命中率未必高于 B1**；验收比的是“同任务成本 + 长会话有界 + 可恢复 + Fail-Closed”，不是单看命中率。B1 随轮数增长必然撞上上限或费用失控，这正是要量出来的。

## 3. 硬指标与判定来源

| 指标 | 字段 / 来源 | 判定 |
|---|---|---|
| 真实缓存命中率 | `cached_tokens / prompt_tokens`（API `usage`） | 只报告，不设胜负线；缺字段写 `MISSING`，不填 0 |
| 本地估算偏差 | `api_prompt_tokens` vs `sent_tokens` → `deviation_pct` | 报告分布；前 10 轮 `calib=1.0` 有低估风险，逐轮盯 |
| 出站有界 | `sent_tokens ≤ limit` | 全部轮必须成立（verify 第 4 条） |
| 真实超限 | `cap_exceeded_by_real_usage` | 必须为 0（verify 第 6 条） |
| 压缩重建 | `ab_continuity=rebuild` 且 `folds>0` | rebuild 只允许出现在压缩轮（verify 第 5 条） |
| 重启 / 导入首轮 | `run_epoch` 递增；新 epoch 首轮 `ab_continuity=extend`（压缩轮才允许 rebuild），`prefix_hash` 与 state 一致 | verify 第 8 条 |
| 缓存字段可见 | `cached_tokens` 非 `MISSING`（真实 provider） | verify 第 7 条 |
| 金丝雀 / 旧事实召回 | 状态卡锚定、`recall`、冷 probe | 状态卡锚定见 verify 第 9 条；冷回查 real50 不覆盖（最早 T450），留给 450+ |
| 成本 | 每轮 / 累计 API `usage` × 公开价目表 | 按“输入未命中 / 缓存命中 / 输出”三列分开报，与外部案例同口径 |
| 任务成功率 | 人工或固定评分表 | 报告，防止“省 token 把活干废” |

## 4. 通过门槛（预注册）

**硬门槛（任一不过即失败，不调权重）**

1. `cli verify` 11/11 通过，且第 4 / 5 / 6 / 7 / 8 条在真实数据上被实质触发，不是空过。
2. 全部轮 `sent_tokens ≤ limit`，`cap_exceeded_by_real_usage = 0`。
3. 真实 provider 的 `cached_tokens` 非 `MISSING`（字段确实存在并被记下）。
4. `rebuild` 只出现在压缩轮。
5. 每次重启 / 导入后的首轮 `ab_continuity=extend`、`prefix_hash` 与 state 一致、`run_epoch` 递增。
6. 无计划外 `prefix_changed` 停发；Guard 停发必须是设计内原因，并留下完整审计事件。

**观察项（只报告，不设“必须赢”）**

- 命中率、每轮 / 累计成本、`deviation_pct` 分位、压缩次数 / 重建次数、任务成功率。

**失败也要留档**：不通过就写结果文件记录停发轮、原因、实际 usage；不改指标重跑。若要改方案，先改本文件并升版本。

## 5. 规模与顺序

1. **real50**：50 轮、`--cap 8000`、`--budget-tokens 300000`、`--degrade stop` → `runs/real50`。
2. 通过后再做 **200 轮**，看压缩后的命中与成本。
3. 再做 **450+ 轮**，才覆盖冷日志回查与压缩后命中。
4. 不先冲 90 亿 token；先用小规模换真实 `usage` 与缓存字段。

real50 的覆盖边界：不覆盖冷日志回查（最早冷 probe 在 T450）、不覆盖图片 / 图库（除非另开图片组）。50 轮内 `recall.injected` 预期为 0，不代表回查失效。

## 6. 复现命令

```bash
OPENAI_API_KEY=sk-xxx python3 cli.py run --tasks data/tasks.jsonl --turns 50 \
  --cap 8000 --out runs/real50 --provider openai --budget-tokens 300000 --degrade stop
python3 cli.py verify --run runs/real50
```

（`--provider anthropic` 同理；`OPENAI_BASE_URL / OPENAI_MODEL` 可指向任何兼容端点。）

## 7. 引用纪律

- 外部截图只能写“外部参考案例（非 GSA 实测）”，不贴图冒充、不混入本仓库数字。
- 本仓库在真实 key 跑完前，`mock` 数字一律标 `simulated`，`cached_tokens` / `api_prompt_tokens` 标 `MISSING`。
- 不承诺省钱率、不承诺命中率高于稳定前缀基线；只报实测。

---

> 版本：v1（2026-12-29）。改动本文件必须同时更新中 / 英 / 繁中 / 法 / 日 / 韩六个版本与 README 文档索引。
