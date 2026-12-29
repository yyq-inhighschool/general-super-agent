# 千轮实验报告（最小 harness v1.8）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 50 轮，初始 cap=800，当前 cap=800（硬顶 1600），card_cap=auto，停止原因：无
- 模型：`mock`；脚本 hash：`e86ed7998b222026`；降级策略：`trim_card,escalate_cap`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 23 条 / 证据账 99 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 85 条 / 8 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 41, 'rebuild': 8}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=24063，completion=652，cached=0（mock 下 cached 恒 0，不代表真实命中）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | seed | 138 | 138 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | first | - |
| 2 | ledger | 206 | 206 | MISSING | MISSING | 800 | 0 | none | 28 | MISSING | extend | - |
| 3 | ledger | 258 | 258 | MISSING | MISSING | 800 | 0 | none | 28 | MISSING | extend | - |
| 4 | ledger | 313 | 313 | MISSING | MISSING | 800 | 0 | none | 28 | MISSING | extend | - |
| 5 | ledger | 365 | 365 | MISSING | MISSING | 800 | 0 | none | 28 | MISSING | extend | - |
| 6 | ledger | 417 | 417 | MISSING | MISSING | 800 | 0 | none | 28 | MISSING | extend | - |
| 7 | ledger | 466 | 466 | MISSING | MISSING | 800 | 0 | none | 28 | MISSING | extend | - |
| 8 | ledger | 517 | 517 | MISSING | MISSING | 800 | 0 | none | 28 | MISSING | extend | - |
| 9 | ledger | 571 | 374 | MISSING | MISSING | 800 | 11 | econ_gate | 121 | MISSING | rebuild | - |
| 10 | probe | 421 | 421 | MISSING | MISSING | 800 | 0 | none | 121 | MISSING | extend | - |
| 11 | ledger | 495 | 495 | MISSING | MISSING | 800 | 0 | none | 121 | MISSING | extend | - |
| 12 | ledger | 548 | 381 | MISSING | MISSING | 800 | 7 | econ_gate | 128 | MISSING | rebuild | - |
| 13 | ledger | 435 | 435 | MISSING | MISSING | 800 | 0 | none | 128 | MISSING | extend | - |
| 14 | ledger | 491 | 491 | MISSING | MISSING | 800 | 0 | none | 128 | MISSING | extend | - |
| 15 | ledger | 544 | 544 | MISSING | MISSING | 800 | 0 | none | 128 | MISSING | extend | - |
| 16 | ledger | 599 | 390 | MISSING | MISSING | 800 | 7 | econ_gate | 127 | MISSING | rebuild | - |
| 17 | ledger | 441 | 441 | MISSING | MISSING | 800 | 0 | none | 127 | MISSING | extend | - |
| 18 | ledger | 494 | 494 | MISSING | MISSING | 800 | 0 | none | 127 | MISSING | extend | - |
| 19 | ledger | 549 | 549 | MISSING | MISSING | 800 | 0 | below_gate | 127 | MISSING | extend | - |
| 20 | seed | 598 | 393 | MISSING | MISSING | 800 | 8 | econ_gate | 136 | MISSING | rebuild | - |
| 21 | ledger | 456 | 456 | MISSING | MISSING | 800 | 0 | none | 154 | MISSING | extend | - |
| 22 | ledger | 509 | 509 | MISSING | MISSING | 800 | 0 | none | 154 | MISSING | extend | - |
| 23 | ledger | 563 | 563 | MISSING | MISSING | 800 | 0 | below_gate | 154 | MISSING | extend | - |
| 24 | ledger | 618 | 618 | MISSING | MISSING | 800 | 0 | below_gate | 154 | MISSING | extend | - |
| 25 | ledger | 671 | 386 | MISSING | MISSING | 800 | 10 | econ_gate | 124 | MISSING | rebuild | - |
| 26 | ledger | 441 | 441 | MISSING | MISSING | 800 | 0 | none | 124 | MISSING | extend | - |
| 27 | ledger | 491 | 491 | MISSING | MISSING | 800 | 0 | none | 124 | MISSING | extend | - |
| 28 | ledger | 544 | 544 | MISSING | MISSING | 800 | 0 | none | 124 | MISSING | extend | - |
| 29 | ledger | 599 | 599 | MISSING | MISSING | 800 | 0 | below_gate | 124 | MISSING | extend | - |
| 30 | ledger | 650 | 650 | MISSING | MISSING | 800 | 0 | below_gate | 124 | MISSING | extend | - |
| 31 | ledger | 705 | 705 | MISSING | MISSING | 800 | 0 | below_gate | 124 | MISSING | extend | - |
| 32 | ledger | 758 | 380 | MISSING | MISSING | 800 | 14 | cap_hard | 123 | MISSING | rebuild | - |
| 33 | ledger | 435 | 435 | MISSING | MISSING | 800 | 0 | none | 123 | MISSING | extend | - |
| 34 | ledger | 490 | 490 | MISSING | MISSING | 800 | 0 | none | 123 | MISSING | extend | - |
| 35 | ledger | 543 | 543 | MISSING | MISSING | 800 | 0 | none | 123 | MISSING | extend | - |
| 36 | ledger | 598 | 598 | MISSING | MISSING | 800 | 0 | below_gate | 123 | MISSING | extend | - |
| 37 | ledger | 648 | 648 | MISSING | MISSING | 800 | 0 | below_gate | 123 | MISSING | extend | - |
| 38 | ledger | 701 | 701 | MISSING | MISSING | 800 | 0 | below_gate | 123 | MISSING | extend | - |
| 39 | ledger | 757 | 379 | MISSING | MISSING | 800 | 14 | cap_hard | 121 | MISSING | rebuild | - |
| 40 | ledger | 430 | 430 | MISSING | MISSING | 800 | 0 | none | 121 | MISSING | extend | - |
| 41 | ledger | 484 | 484 | MISSING | MISSING | 800 | 0 | none | 121 | MISSING | extend | - |
| 42 | ledger | 537 | 537 | MISSING | MISSING | 800 | 0 | none | 121 | MISSING | extend | - |
| 43 | ledger | 592 | 592 | MISSING | MISSING | 800 | 0 | below_gate | 121 | MISSING | extend | - |
| 44 | ledger | 647 | 647 | MISSING | MISSING | 800 | 0 | below_gate | 121 | MISSING | extend | - |
| 45 | ledger | 700 | 700 | MISSING | MISSING | 800 | 0 | below_gate | 121 | MISSING | extend | - |
| 46 | ledger | 755 | 385 | MISSING | MISSING | 800 | 14 | cap_hard | 122 | MISSING | rebuild | - |
| 47 | ledger | 436 | 436 | MISSING | MISSING | 800 | 0 | none | 122 | MISSING | extend | - |
| 48 | ledger | 489 | 489 | MISSING | MISSING | 800 | 0 | none | 122 | MISSING | extend | - |
| 49 | ledger | 544 | 544 | MISSING | MISSING | 800 | 0 | none | 122 | MISSING | extend | - |
| 50 | ledger | 595 | 595 | MISSING | MISSING | 800 | 0 | below_gate | 122 | MISSING | extend | - |

## 探针：位置 + 回查 + 答案（金丝雀 = 卡里也有、不裁；冷日志 probe = 只在 cold）

| 轮 | 金丝雀 | 状态卡 | 近期B | 冷日志 | 本轮回查 | 命中指针 | 答案含事实 |
|---|---|---|---|---|---|---|---|
| 10 | CANARY-A | True | False | True | False | - | True |

冷日志专属 probe：0 条；其中「卡里没有 + 本轮注入 + 答对」真回查命中 0 条（[]）。只有开注入答对、`--recall-max-tokens 0` 时答不出，才算回查收益；单跑一次不算。
