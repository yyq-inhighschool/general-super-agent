# 千轮实验报告（最小 harness v1.5）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 9 轮，初始 cap=800，当前 cap=800（硬顶 1600），card_cap=auto，停止原因：无
- 模型：`mock`；脚本 hash：`4c83a24e2ca91fa8`；降级策略：`trim_card,escalate_cap`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 0 条 / 证据账 15 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 0 条 / 0 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 8}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 图片：2 张入账（文字摘要进上下文，原图字节不进请求）；原图回看 2 次（整 run 上限 8）；摘要上限 80 tokens / 单次细读上限 200 tokens
- 图片库：2 张（blob 合计 8563 字节，常驻磁盘、不占上下文）；关键词检索 0 次（仅 image_find 轮，块 ≤ 160 tokens、top-5）
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=2978，completion=61，cached=0（mock 下 cached 恒 0，不代表真实命中）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | image | 167 | 167 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | first | - |
| 2 | text | 192 | 192 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 3 | text | 218 | 218 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 4 | image_probe | 297 | 297 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 5 | image | 338 | 338 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 6 | text | 362 | 362 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 7 | image_probe | 434 | 434 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 8 | image | 476 | 476 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 9 | text | 494 | 494 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |

## 图片账本（摘要常驻 / 原图按需）

| id | 首见轮 | sha256 | 字节 | 摘要来源 | 摘要 tokens | 回看次数 | 摘要 |
|---|---|---|---|---|---|---|---|
| img-1 | 1 | 243814eddfda5be7 | 4381 | fixture | 18 | 1 | 监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h |
| img-2 | 5 | 1c0d84c29c45b6e1 | 4182 | fixture | 18 | 1 | 发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30 |

原图回看合计 2 次；细读文本仅当轮注入、用完丢弃（不写回 B/history）；相同 sha256 的图复用同一摘要。
