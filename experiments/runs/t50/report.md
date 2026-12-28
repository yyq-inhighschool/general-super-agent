# 千轮实验报告（最小 harness v1.8）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 50 轮，初始 cap=800，当前 cap=800（硬顶 1600），card_cap=auto，停止原因：无
- 模型：`mock`；脚本 hash：`7cb6e0838b94fda9`；降级策略：`trim_card,escalate_cap`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 33 条 / 证据账 99 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 89 条 / 8 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 41, 'rebuild': 8}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=24092，completion=700，cached=0（mock 下 cached 恒 0，不代表真实命中）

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
| 10 | probe | 537 | 537 | MISSING | MISSING | 800 | 0 | none | 121 | MISSING | extend | - |
| 11 | ledger | 544 | 544 | MISSING | MISSING | 800 | 0 | none | 121 | MISSING | extend | - |
| 12 | ledger | 597 | 321 | MISSING | MISSING | 800 | 9 | econ_gate | 135 | MISSING | rebuild | - |
| 13 | ledger | 375 | 375 | MISSING | MISSING | 800 | 0 | none | 135 | MISSING | extend | - |
| 14 | ledger | 431 | 431 | MISSING | MISSING | 800 | 0 | none | 135 | MISSING | extend | - |
| 15 | ledger | 484 | 484 | MISSING | MISSING | 800 | 0 | none | 135 | MISSING | extend | - |
| 16 | ledger | 539 | 539 | MISSING | MISSING | 800 | 0 | none | 135 | MISSING | extend | - |
| 17 | ledger | 589 | 391 | MISSING | MISSING | 800 | 7 | econ_gate | 133 | MISSING | rebuild | - |
| 18 | ledger | 444 | 444 | MISSING | MISSING | 800 | 0 | none | 133 | MISSING | extend | - |
| 19 | ledger | 499 | 499 | MISSING | MISSING | 800 | 0 | none | 133 | MISSING | extend | - |
| 20 | seed | 548 | 548 | MISSING | MISSING | 800 | 0 | below_gate | 133 | MISSING | extend | - |
| 21 | ledger | 611 | 377 | MISSING | MISSING | 800 | 8 | econ_gate | 129 | MISSING | rebuild | - |
| 22 | ledger | 430 | 430 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 23 | ledger | 484 | 484 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 24 | ledger | 540 | 540 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 25 | ledger | 593 | 593 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 26 | ledger | 648 | 648 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 27 | ledger | 698 | 387 | MISSING | MISSING | 800 | 12 | econ_gate | 129 | MISSING | rebuild | - |
| 28 | ledger | 440 | 440 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 29 | ledger | 495 | 495 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 30 | ledger | 546 | 546 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 31 | ledger | 600 | 600 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 32 | ledger | 653 | 653 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 33 | ledger | 708 | 708 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 34 | ledger | 763 | 391 | MISSING | MISSING | 800 | 14 | cap_hard | 129 | MISSING | rebuild | - |
| 35 | ledger | 444 | 444 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 36 | ledger | 499 | 499 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 37 | ledger | 549 | 549 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 38 | ledger | 602 | 602 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 39 | ledger | 658 | 658 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 40 | ledger | 709 | 709 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 41 | ledger | 763 | 389 | MISSING | MISSING | 800 | 14 | cap_hard | 129 | MISSING | rebuild | - |
| 42 | ledger | 442 | 442 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 43 | ledger | 496 | 496 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 44 | ledger | 551 | 551 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 45 | ledger | 604 | 604 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 46 | ledger | 659 | 659 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 47 | ledger | 710 | 710 | MISSING | MISSING | 800 | 0 | below_gate | 129 | MISSING | extend | - |
| 48 | ledger | 763 | 386 | MISSING | MISSING | 800 | 14 | cap_hard | 129 | MISSING | rebuild | - |
| 49 | ledger | 442 | 442 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |
| 50 | ledger | 493 | 493 | MISSING | MISSING | 800 | 0 | none | 129 | MISSING | extend | - |

## 探针：位置 + 回查 + 答案（金丝雀 = 卡里也有、不裁；冷日志 probe = 只在 cold）

| 轮 | 金丝雀 | 状态卡 | 近期B | 冷日志 | 本轮回查 | 命中指针 | 答案含事实 |
|---|---|---|---|---|---|---|---|
| 10 | CANARY-A | True | False | True | True | cold://t1/80df85ffb98b | True |

冷日志专属 probe：0 条；其中「卡里没有 + 本轮注入 + 答对」真回查命中 0 条（[]）。只有开注入答对、`--recall-max-tokens 0` 时答不出，才算回查收益；单跑一次不算。
