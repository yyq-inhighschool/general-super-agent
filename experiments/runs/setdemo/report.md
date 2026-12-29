# 千轮实验报告（最小 harness v1.8）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 5 轮，初始 cap=800，当前 cap=800（硬顶 1600），card_cap=auto，停止原因：无
- 模型：`mock`；脚本 hash：`65b10b0d75641d74`；降级策略：`trim_card,escalate_cap`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 0 条 / 证据账 9 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 0 条 / 0 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 4}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 图库：3 张（语义表按分类分区 `album/<cat>.tsv` 常驻磁盘、不进上下文；每轮只追加变化行，单类行数超限自动压实 0 次，当前 3 行）；热区 3 张 ≤ 64、原图保留 3 张 ≤ 96（已清理 0 张、释放 0 字节、purge_mode=delete）、盘上原图 12706 字节
- 图片：文字摘要进上下文、原图字节不进请求；原图回看 2 次（其中按语义表转述 0 次；整 run 上限 8）；摘要上限 80 tokens / 单次细读上限 200 tokens
- 图片集：保留最近 1 个 / 共 1 个（多图合一块 ≤ 200 tokens、最多展开 8 张；环形只留最近 64 个）
- 图片库：关键词检索 0 次（仅 image_find 轮、查语义表，块 ≤ 160 tokens、top-5）；分类目录 0 次（只回每类一行，块 ≤ 120 tokens、最多 8 类）；purged 行标 `(t轮·仅表)`，image_probe 时按表那一行转述
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=1721，completion=50，cached=0（mock 下 cached 恒 0，不代表真实命中）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | image | 257 | 257 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | first | - |
| 2 | text | 290 | 290 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 3 | image_probe | 366 | 366 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 4 | image_probe | 410 | 410 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 5 | text | 398 | 398 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |

## 图库分类（每类一个分区文件 `album/<cat>.tsv`；目录块只列每类一行）

| 分类 | 张数 | hot | cold | purged | 最近触碰轮 | 代表标签 |
|---|---|---|---|---|---|---|
| 值班 | 1 | 1 | 0 | 0 | 1 | 11-30 ops-7 ops-9 |
| 发布 | 1 | 1 | 0 | 0 | 1 | 11-30 v2.3.1 单截 |
| 告警 | 1 | 1 | 0 | 0 | 1 | 3 48h alt-77 |

`image_find` 三种取法：`mode=cats` 只回这张分类目录（每类一行、≤ 120 tokens）；`cat=<类>` 只打开该类分区检索/列最近；不带 cat 全库检索时附命中分布。

## 图库语义表（`album/<cat>.tsv`，磁盘常驻；不进 A/B/状态卡，模型 image_find / image_probe 时才按需取行）

| 分类 | 编号 | id | 首见轮 | 最近触碰 | 状态 | 标签 | 摘要 |
|---|---|---|---|---|---|---|---|
| 告警 | 1 | img-1 | 1 | 1 | hot | 3 48h alt-77 告警 回滚 截图 控面 条告 | 监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h |
| 发布 | 2 | img-2 | 1 | 1 | hot | 11-30 v2.3.1 单截 发布 审批 布单 待审 截图 | 发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30 |
| 值班 | 3 | img-3 | 1 | 1 | hot | 11-30 ops-7 ops-9 主值 值班 备份 截图 班表 | 值班表截图：主值班 ops-7，备份 ops-9，窗口 11-30 |

状态：`hot` 在热区（state.images，完整记录）｜`cold` 只在表里、原图在盘｜`purged` 原图已清、表行保留。检索/转述只把命中的少数行压成有界块注入本轮，用完丢弃。

## 图片账本（热区：state.images 只留最近 &le; 64 张）

| id | 首见轮 | sha256 | 字节 | 摘要来源 | 摘要 tokens | 回看次数 | 摘要 |
|---|---|---|---|---|---|---|---|
| img-1 | 1 | 243814eddfda5be7 | 4381 | fixture | 18 | 0 | 监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h |
| img-2 | 1 | 1c0d84c29c45b6e1 | 4182 | fixture | 18 | 1 | 发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30 |
| img-3 | 1 | b654168bbcf61a7d | 4143 | fixture | 19 | 1 | 值班表截图：主值班 ops-7，备份 ops-9，窗口 11-30 |

原图回看合计 2 次（按语义表转述 0 次）；细读/转述文本仅当轮注入、用完丢弃（不写回 B/history）；相同 sha256 的图复用同一摘要。

## 图片集（多张图合一块，块长有界）

| id | 轮 | 张数 | 展开摘要 | 仅指针 | 未展开 | tokens / 上限 | 成员 |
|---|---|---|---|---|---|---|---|
| set-1 | 1 | 3 | 3 | 0 | 0 | 130 / 200 | img-1, img-2, img-3 |

同一个块里：整行放得下就带摘要，放不下退成 `- [id] att://<sha12>`，再放不下只计 `…余下 k 张`；所有成员照常在图库表里，`image_probe` 可按 id 回看（原图已清则按表转述）。
