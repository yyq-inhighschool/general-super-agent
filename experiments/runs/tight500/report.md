# 千轮实验报告（最小 harness v1.8）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 10 轮，初始 cap=500，当前 cap=500（硬顶 1000），card_cap=auto，停止原因：无
- 模型：`mock`；脚本 hash：`7cb6e0838b94fda9`；降级策略：`trim_card,escalate_cap`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 7 条 / 证据账 20 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 18 条 / 2 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 7, 'rebuild': 2}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=2829，completion=185，cached=0（mock 下 cached 恒 0，不代表真实命中）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | seed | 138 | 138 | MISSING | MISSING | 500 | 0 | none | 1 | MISSING | first | - |
| 2 | ledger | 206 | 206 | MISSING | MISSING | 500 | 0 | none | 28 | MISSING | extend | - |
| 3 | ledger | 258 | 258 | MISSING | MISSING | 500 | 0 | none | 28 | MISSING | extend | - |
| 4 | ledger | 313 | 313 | MISSING | MISSING | 500 | 0 | none | 28 | MISSING | extend | - |
| 5 | ledger | 365 | 365 | MISSING | MISSING | 500 | 0 | below_gate | 28 | MISSING | extend | - |
| 6 | ledger | 417 | 417 | MISSING | MISSING | 500 | 0 | below_gate | 28 | MISSING | extend | - |
| 7 | ledger | 466 | 220 | MISSING | MISSING | 500 | 11 | cap_hard | 72 | MISSING | rebuild | - |
| 8 | ledger | 271 | 271 | MISSING | MISSING | 500 | 0 | none | 72 | MISSING | extend | - |
| 9 | ledger | 325 | 325 | MISSING | MISSING | 500 | 0 | none | 72 | MISSING | extend | - |
| 10 | probe | 488 | 316 | MISSING | MISSING | 500 | 7 | cap_hard | 72 | MISSING | rebuild | - |

## 探针：位置 + 回查 + 答案（金丝雀 = 卡里也有、不裁；冷日志 probe = 只在 cold）

| 轮 | 金丝雀 | 状态卡 | 近期B | 冷日志 | 本轮回查 | 命中指针 | 答案含事实 |
|---|---|---|---|---|---|---|---|
| 10 | CANARY-A | True | False | True | True | cold://t1/80df85ffb98b | True |

冷日志专属 probe：0 条；其中「卡里没有 + 本轮注入 + 答对」真回查命中 0 条（[]）。只有开注入答对、`--recall-max-tokens 0` 时答不出，才算回查收益；单跑一次不算。
