# 千轮实验报告（最小 harness v1.8）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 127 轮，初始 cap=800，当前 cap=800（硬顶 1600），card_cap=auto，停止原因：无
- 模型：`mock`；脚本 hash：`619f3b653a317464`；降级策略：`stop`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 232 条 / 证据账 254 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 246 条 / 38 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 88, 'rebuild': 38}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 图库：120 张（语义表按分类分区 `album/<cat>.tsv` 常驻磁盘、不进上下文；每轮只追加变化行，单类行数超限自动压实 0 次，当前 200 行）；热区 64 张 ≤ 64、原图保留 96 张 ≤ 96（已清理 24 张、释放 4519 字节、purge_mode=delete）、盘上原图 18073 字节
- 图片：文字摘要进上下文、原图字节不进请求；原图回看 1 次（其中按语义表转述 0 次；整 run 上限 8）；摘要上限 80 tokens / 单次细读上限 200 tokens
- 图片库：关键词检索 4 次（仅 image_find 轮、查语义表，块 ≤ 160 tokens、top-5）；分类目录 1 次（只回每类一行，块 ≤ 120 tokens、最多 8 类）；purged 行标 `(t轮·仅表)`，image_probe 时按表那一行转述
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=57132，completion=1014，cached=0（mock 下 cached 恒 0，不代表真实命中）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | image | 165 | 165 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | first | - |
| 2 | image | 236 | 236 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 3 | image | 308 | 308 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 4 | image | 380 | 380 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 5 | image | 452 | 452 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 6 | image | 527 | 527 | MISSING | MISSING | 800 | 0 | none | 1 | MISSING | extend | - |
| 7 | image | 599 | 373 | MISSING | MISSING | 800 | 7 | econ_gate | 54 | MISSING | rebuild | - |
| 8 | image | 446 | 446 | MISSING | MISSING | 800 | 0 | none | 54 | MISSING | extend | - |
| 9 | image | 518 | 518 | MISSING | MISSING | 800 | 0 | none | 54 | MISSING | extend | - |
| 10 | image | 592 | 373 | MISSING | MISSING | 800 | 8 | econ_gate | 127 | MISSING | rebuild | - |
| 11 | image | 447 | 447 | MISSING | MISSING | 800 | 0 | none | 127 | MISSING | extend | - |
| 12 | image | 521 | 521 | MISSING | MISSING | 800 | 0 | none | 127 | MISSING | extend | - |
| 13 | image | 595 | 364 | MISSING | MISSING | 800 | 6 | econ_gate | 117 | MISSING | rebuild | - |
| 14 | image | 440 | 440 | MISSING | MISSING | 800 | 0 | none | 117 | MISSING | extend | - |
| 15 | image | 513 | 513 | MISSING | MISSING | 800 | 0 | none | 117 | MISSING | extend | - |
| 16 | image | 589 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 17 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 18 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 19 | image | 587 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 20 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 21 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 22 | image | 587 | 360 | MISSING | MISSING | 800 | 6 | econ_gate | 112 | MISSING | rebuild | - |
| 23 | image | 434 | 434 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 24 | image | 510 | 510 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 25 | image | 584 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 26 | image | 439 | 439 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 27 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 28 | image | 586 | 361 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 29 | image | 436 | 436 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 30 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 31 | image | 586 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 32 | image | 440 | 440 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 33 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 34 | image | 588 | 362 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 35 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 36 | image | 511 | 511 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 37 | image | 585 | 362 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 38 | image | 438 | 438 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 39 | image | 511 | 511 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 40 | image | 587 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 41 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 42 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 43 | image | 587 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 44 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 45 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 46 | image | 587 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 47 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 48 | image | 513 | 513 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 49 | image | 587 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 50 | image | 439 | 439 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 51 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 52 | image | 586 | 361 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 53 | image | 436 | 436 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 54 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 55 | image | 586 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 56 | image | 440 | 440 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 57 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 58 | image | 588 | 362 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 59 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 60 | image | 511 | 511 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 61 | image | 585 | 362 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 62 | image | 438 | 438 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 63 | image | 511 | 511 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 64 | image | 587 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 65 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 66 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 67 | image | 587 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 68 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 69 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 70 | image | 587 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 71 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 72 | image | 513 | 513 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 73 | image | 587 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 74 | image | 439 | 439 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 75 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 76 | image | 586 | 361 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 77 | image | 436 | 436 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 78 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 79 | image | 586 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 80 | image | 440 | 440 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 81 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 82 | image | 588 | 362 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 83 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 84 | image | 511 | 511 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 85 | image | 585 | 362 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 86 | image | 438 | 438 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 87 | image | 511 | 511 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 88 | image | 587 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 89 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 90 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 91 | image | 587 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 92 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 93 | image | 512 | 512 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 94 | image | 587 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 95 | image | 437 | 437 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 96 | image | 513 | 513 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 97 | image | 587 | 365 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 98 | image | 439 | 439 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 99 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 100 | image | 588 | 363 | MISSING | MISSING | 800 | 6 | econ_gate | 115 | MISSING | rebuild | - |
| 101 | image | 438 | 438 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 102 | image | 517 | 517 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 103 | image | 593 | 593 | MISSING | MISSING | 800 | 0 | below_gate | 115 | MISSING | extend | - |
| 104 | image | 670 | 368 | MISSING | MISSING | 800 | 8 | econ_gate | 116 | MISSING | rebuild | - |
| 105 | image | 443 | 443 | MISSING | MISSING | 800 | 0 | none | 116 | MISSING | extend | - |
| 106 | image | 520 | 520 | MISSING | MISSING | 800 | 0 | none | 116 | MISSING | extend | - |
| 107 | image | 596 | 596 | MISSING | MISSING | 800 | 0 | below_gate | 116 | MISSING | extend | - |
| 108 | image | 671 | 671 | MISSING | MISSING | 800 | 0 | below_gate | 116 | MISSING | extend | - |
| 109 | image | 748 | 363 | MISSING | MISSING | 800 | 10 | cap_hard | 112 | MISSING | rebuild | - |
| 110 | image | 440 | 440 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 111 | image | 516 | 516 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 112 | image | 593 | 593 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 113 | image | 668 | 668 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 114 | image | 745 | 364 | MISSING | MISSING | 800 | 10 | cap_hard | 112 | MISSING | rebuild | - |
| 115 | image | 442 | 442 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 116 | image | 515 | 515 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 117 | image | 591 | 591 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 118 | image | 668 | 668 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 119 | image | 744 | 364 | MISSING | MISSING | 800 | 10 | cap_hard | 112 | MISSING | rebuild | - |
| 120 | image | 442 | 442 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 121 | image_find | 567 | 567 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 122 | image_find | 758 | 419 | MISSING | MISSING | 800 | 9 | cap_hard | 145 | MISSING | rebuild | - |
| 123 | image_find | 608 | 608 | MISSING | MISSING | 800 | 0 | below_gate | 145 | MISSING | extend | - |
| 124 | image_find | 764 | 383 | MISSING | MISSING | 800 | 4 | cap_hard | 145 | MISSING | rebuild | - |
| 125 | image_find | 558 | 558 | MISSING | MISSING | 800 | 0 | below_gate | 145 | MISSING | extend | - |
| 126 | image_probe | 653 | 653 | MISSING | MISSING | 800 | 0 | below_gate | 145 | MISSING | extend | - |
| 127 | text | 640 | 640 | MISSING | MISSING | 800 | 0 | below_gate | 145 | MISSING | extend | - |

## 图库分类（每类一个分区文件 `album/<cat>.tsv`；目录块只列每类一行）

| 分类 | 张数 | hot | cold | purged | 最近触碰轮 | 代表标签 |
|---|---|---|---|---|---|---|
| 发布 | 50 | 27 | 13 | 10 | 120 | 12 11-30 48h |
| 值班 | 45 | 24 | 12 | 9 | 117 | ops-7 ops-9 12 |
| 告警 | 25 | 13 | 7 | 5 | 118 | alt-77 11-30 100 |

`image_find` 三种取法：`mode=cats` 只回这张分类目录（每类一行、≤ 120 tokens）；`cat=<类>` 只打开该类分区检索/列最近；不带 cat 全库检索时附命中分布。

## 图库语义表（`album/<cat>.tsv`，磁盘常驻；不进 A/B/状态卡，模型 image_find / image_probe 时才按需取行）

| 分类 | 编号 | id | 首见轮 | 最近触碰 | 状态 | 标签 | 摘要 |
|---|---|---|---|---|---|---|---|
| 发布 | 1 | img-1 | 1 | 1 | purged | 1 48h ab-001 于第 回滚 截图 批 控面 | 监控面板截图：编号 AB-001，回滚窗口 48h，登记于第 1 批 |
| 值班 | 2 | img-2 | 2 | 2 | purged | 2 ab-002 ops-7 主值 于第 值班 单截 发布 | 发布单截图：编号 AB-002，主值班 ops-7，登记于第 2 批 |
| 值班 | 3 | img-3 | 3 | 3 | purged | 3 ab-003 v2.3.1 于第 值班 截图 批 版本 | 值班表截图：编号 AB-003，版本 v2.3.1，登记于第 3 批 |
| 告警 | 4 | img-4 | 4 | 4 | purged | 4 ab-004 于第 单截 告警 审批 待审 截图 | 告警单截图：编号 AB-004，状态 待审批，登记于第 4 批 |
| 值班 | 5 | img-5 | 5 | 5 | purged | 5 ab-005 ops-9 于第 单截 回滚 备份 截图 | 回滚单截图：编号 AB-005，备份 ops-9，登记于第 5 批 |
| 告警 | 6 | img-6 | 6 | 6 | purged | 6 ab-006 alt-77 于第 单截 发布 告警 布检 | 发布检查单截图：编号 AB-006，告警编号 ALT-77，登记于第 6 批 |
| 发布 | 7 | img-7 | 7 | 7 | purged | 12 7 ab-007 于第 度批 截图 批 批次 | 监控面板截图：编号 AB-007，灰度批次 12，登记于第 7 批 |
| 发布 | 8 | img-8 | 8 | 8 | purged | 11-30 8 ab-008 于第 份窗 单截 发布 备份 | 发布单截图：编号 AB-008，备份窗口 11-30，登记于第 8 批 |
| 值班 | 9 | img-9 | 9 | 9 | purged | 48h 9 ab-009 于第 值班 回滚 截图 批 | 值班表截图：编号 AB-009，回滚窗口 48h，登记于第 9 批 |
| 值班 | 10 | img-10 | 10 | 10 | purged | 10 ab-010 ops-7 主值 于第 值班 单截 告警 | 告警单截图：编号 AB-010，主值班 ops-7，登记于第 10 批 |
| … | 中间 70 行略（见 album/<cat>.tsv） | | | | | | |
| 值班 | 81 | img-81 | 81 | 81 | hot | 48h 81 ab-081 于第 值班 回滚 截图 批 | 值班表截图：编号 AB-081，回滚窗口 48h，登记于第 81 批 |
| 值班 | 82 | img-82 | 82 | 82 | hot | 82 ab-082 ops-7 主值 于第 值班 单截 告警 | 告警单截图：编号 AB-082，主值班 ops-7，登记于第 82 批 |
| 发布 | 83 | img-83 | 83 | 83 | hot | 83 ab-083 v2.3.1 于第 单截 回滚 截图 批 | 回滚单截图：编号 AB-083，版本 v2.3.1，登记于第 83 批 |
| 发布 | 84 | img-84 | 84 | 84 | hot | 84 ab-084 于第 单截 发布 审批 布检 待审 | 发布检查单截图：编号 AB-084，状态 待审批，登记于第 84 批 |
| 值班 | 85 | img-85 | 85 | 85 | hot | 85 ab-085 ops-9 于第 备份 截图 批 控面 | 监控面板截图：编号 AB-085，备份 ops-9，登记于第 85 批 |
| 告警 | 86 | img-86 | 86 | 86 | hot | 86 ab-086 alt-77 于第 单截 发布 告警 布单 | 发布单截图：编号 AB-086，告警编号 ALT-77，登记于第 86 批 |
| 值班 | 87 | img-87 | 87 | 87 | hot | 12 87 ab-087 于第 值班 度批 截图 批 | 值班表截图：编号 AB-087，灰度批次 12，登记于第 87 批 |
| 告警 | 88 | img-88 | 88 | 88 | hot | 11-30 88 ab-088 于第 份窗 单截 告警 备份 | 告警单截图：编号 AB-088，备份窗口 11-30，登记于第 88 批 |
| 发布 | 89 | img-89 | 89 | 89 | hot | 48h 89 ab-089 于第 单截 回滚 截图 批 | 回滚单截图：编号 AB-089，回滚窗口 48h，登记于第 89 批 |
| 值班 | 90 | img-90 | 90 | 90 | hot | 90 ab-090 ops-7 主值 于第 值班 单截 发布 | 发布检查单截图：编号 AB-090，主值班 ops-7，登记于第 90 批 |
| 发布 | 91 | img-91 | 91 | 91 | hot | 91 ab-091 v2.3.1 于第 截图 批 控面 板截 | 监控面板截图：编号 AB-091，版本 v2.3.1，登记于第 91 批 |
| 发布 | 92 | img-92 | 92 | 92 | hot | 92 ab-092 于第 单截 发布 审批 布单 待审 | 发布单截图：编号 AB-092，状态 待审批，登记于第 92 批 |
| 值班 | 93 | img-93 | 93 | 93 | hot | 93 ab-093 ops-9 于第 值班 备份 截图 批 | 值班表截图：编号 AB-093，备份 ops-9，登记于第 93 批 |
| 告警 | 94 | img-94 | 94 | 94 | hot | 94 ab-094 alt-77 于第 单截 告警 截图 批 | 告警单截图：编号 AB-094，告警编号 ALT-77，登记于第 94 批 |
| 发布 | 95 | img-95 | 95 | 95 | hot | 12 95 ab-095 于第 单截 回滚 度批 截图 | 回滚单截图：编号 AB-095，灰度批次 12，登记于第 95 批 |
| 发布 | 96 | img-96 | 96 | 96 | hot | 11-30 96 ab-096 于第 份窗 单截 发布 备份 | 发布检查单截图：编号 AB-096，备份窗口 11-30，登记于第 96 批 |
| 发布 | 97 | img-97 | 97 | 97 | hot | 48h 97 ab-097 于第 回滚 截图 批 控面 | 监控面板截图：编号 AB-097，回滚窗口 48h，登记于第 97 批 |
| 值班 | 98 | img-98 | 98 | 98 | hot | 98 ab-098 ops-7 主值 于第 值班 单截 发布 | 发布单截图：编号 AB-098，主值班 ops-7，登记于第 98 批 |
| 值班 | 99 | img-99 | 99 | 99 | hot | 99 ab-099 v2.3.1 于第 值班 截图 批 版本 | 值班表截图：编号 AB-099，版本 v2.3.1，登记于第 99 批 |
| 告警 | 100 | img-100 | 100 | 100 | hot | 100 ab-100 于第 单截 告警 审批 待审 截图 | 告警单截图：编号 AB-100，状态 待审批，登记于第 100 批 |
| 值班 | 101 | img-101 | 101 | 101 | hot | 101 ab-101 ops-9 于第 单截 回滚 备份 截图 | 回滚单截图：编号 AB-101，备份 ops-9，登记于第 101 批 |
| 告警 | 102 | img-102 | 102 | 102 | hot | 102 ab-102 alt-77 于第 单截 发布 告警 布检 | 发布检查单截图：编号 AB-102，告警编号 ALT-77，登记于第 102 批 |
| 发布 | 103 | img-103 | 103 | 103 | hot | 103 12 ab-103 于第 度批 截图 批 批次 | 监控面板截图：编号 AB-103，灰度批次 12，登记于第 103 批 |
| 发布 | 104 | img-104 | 104 | 104 | hot | 104 11-30 ab-104 于第 份窗 单截 发布 备份 | 发布单截图：编号 AB-104，备份窗口 11-30，登记于第 104 批 |
| 值班 | 105 | img-105 | 105 | 105 | hot | 105 48h ab-105 于第 值班 回滚 截图 批 | 值班表截图：编号 AB-105，回滚窗口 48h，登记于第 105 批 |
| 值班 | 106 | img-106 | 106 | 106 | hot | 106 ab-106 ops-7 主值 于第 值班 单截 告警 | 告警单截图：编号 AB-106，主值班 ops-7，登记于第 106 批 |
| 发布 | 107 | img-107 | 107 | 107 | hot | 107 ab-107 v2.3.1 于第 单截 回滚 截图 批 | 回滚单截图：编号 AB-107，版本 v2.3.1，登记于第 107 批 |
| 发布 | 108 | img-108 | 108 | 108 | hot | 108 ab-108 于第 单截 发布 审批 布检 待审 | 发布检查单截图：编号 AB-108，状态 待审批，登记于第 108 批 |
| 值班 | 109 | img-109 | 109 | 109 | hot | 109 ab-109 ops-9 于第 备份 截图 批 控面 | 监控面板截图：编号 AB-109，备份 ops-9，登记于第 109 批 |
| 告警 | 110 | img-110 | 110 | 110 | hot | 110 ab-110 alt-77 于第 单截 发布 告警 布单 | 发布单截图：编号 AB-110，告警编号 ALT-77，登记于第 110 批 |
| 值班 | 111 | img-111 | 111 | 111 | hot | 111 12 ab-111 于第 值班 度批 截图 批 | 值班表截图：编号 AB-111，灰度批次 12，登记于第 111 批 |
| 告警 | 112 | img-112 | 112 | 112 | hot | 11-30 112 ab-112 于第 份窗 单截 告警 备份 | 告警单截图：编号 AB-112，备份窗口 11-30，登记于第 112 批 |
| 发布 | 113 | img-113 | 113 | 113 | hot | 113 48h ab-113 于第 单截 回滚 截图 批 | 回滚单截图：编号 AB-113，回滚窗口 48h，登记于第 113 批 |
| 值班 | 114 | img-114 | 114 | 114 | hot | 114 ab-114 ops-7 主值 于第 值班 单截 发布 | 发布检查单截图：编号 AB-114，主值班 ops-7，登记于第 114 批 |
| 发布 | 115 | img-115 | 115 | 115 | hot | 115 ab-115 v2.3.1 于第 截图 批 控面 板截 | 监控面板截图：编号 AB-115，版本 v2.3.1，登记于第 115 批 |
| 发布 | 116 | img-116 | 116 | 116 | hot | 116 ab-116 于第 单截 发布 审批 布单 待审 | 发布单截图：编号 AB-116，状态 待审批，登记于第 116 批 |
| 值班 | 117 | img-117 | 117 | 117 | hot | 117 ab-117 ops-9 于第 值班 备份 截图 批 | 值班表截图：编号 AB-117，备份 ops-9，登记于第 117 批 |
| 告警 | 118 | img-118 | 118 | 118 | hot | 118 ab-118 alt-77 于第 单截 告警 截图 批 | 告警单截图：编号 AB-118，告警编号 ALT-77，登记于第 118 批 |
| 发布 | 119 | img-119 | 119 | 119 | hot | 119 12 ab-119 于第 单截 回滚 度批 截图 | 回滚单截图：编号 AB-119，灰度批次 12，登记于第 119 批 |
| 发布 | 120 | img-120 | 120 | 120 | hot | 11-30 120 ab-120 于第 份窗 单截 发布 备份 | 发布检查单截图：编号 AB-120，备份窗口 11-30，登记于第 120 批 |

状态：`hot` 在热区（state.images，完整记录）｜`cold` 只在表里、原图在盘｜`purged` 原图已清、表行保留。检索/转述只把命中的少数行压成有界块注入本轮，用完丢弃。

## 图片账本（热区：state.images 只留最近 &le; 64 张）

| id | 首见轮 | sha256 | 字节 | 摘要来源 | 摘要 tokens | 回看次数 | 摘要 |
|---|---|---|---|---|---|---|---|
| img-57 | 57 | 620a89a85f4a52ae | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-057，回滚窗口 48h，登记于第 57 批 |
| img-58 | 58 | 207fa59d91820688 | 188 | fixture | 21 | 0 | 告警单截图：编号 AB-058，主值班 ops-7，登记于第 58 批 |
| img-59 | 59 | c1c8377b492d135e | 188 | fixture | 21 | 0 | 回滚单截图：编号 AB-059，版本 v2.3.1，登记于第 59 批 |
| img-60 | 60 | 7169d7498b7d99c9 | 184 | fixture | 20 | 0 | 发布检查单截图：编号 AB-060，状态 待审批，登记于第 60 批 |
| img-61 | 61 | 18ef5e3015cd7f65 | 188 | fixture | 21 | 0 | 监控面板截图：编号 AB-061，备份 ops-9，登记于第 61 批 |
| img-62 | 62 | 2cfe575bfce37458 | 188 | fixture | 22 | 0 | 发布单截图：编号 AB-062，告警编号 ALT-77，登记于第 62 批 |
| img-63 | 63 | fee425e914d9a005 | 189 | fixture | 19 | 0 | 值班表截图：编号 AB-063，灰度批次 12，登记于第 63 批 |
| img-64 | 64 | ecc4e3eb989a780b | 189 | fixture | 21 | 0 | 告警单截图：编号 AB-064，备份窗口 11-30，登记于第 64 批 |
| img-65 | 65 | 5acb852bdd9df8d3 | 188 | fixture | 20 | 0 | 回滚单截图：编号 AB-065，回滚窗口 48h，登记于第 65 批 |
| img-66 | 66 | 9f379b60cd54193c | 188 | fixture | 22 | 0 | 发布检查单截图：编号 AB-066，主值班 ops-7，登记于第 66 批 |
| img-67 | 67 | 0f77454fcc9fa8e8 | 188 | fixture | 21 | 0 | 监控面板截图：编号 AB-067，版本 v2.3.1，登记于第 67 批 |
| img-68 | 68 | 8bb6f9b979e208d7 | 189 | fixture | 19 | 0 | 发布单截图：编号 AB-068，状态 待审批，登记于第 68 批 |
| img-69 | 69 | feade843e46c7448 | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-069，备份 ops-9，登记于第 69 批 |
| img-70 | 70 | 449530be7d2abb04 | 188 | fixture | 22 | 0 | 告警单截图：编号 AB-070，告警编号 ALT-77，登记于第 70 批 |
| img-71 | 71 | ee148de7daf40d19 | 188 | fixture | 19 | 0 | 回滚单截图：编号 AB-071，灰度批次 12，登记于第 71 批 |
| img-72 | 72 | be1a8ee36989d5a2 | 189 | fixture | 22 | 0 | 发布检查单截图：编号 AB-072，备份窗口 11-30，登记于第 72 批 |
| img-73 | 73 | 0779cb01ee40a1ac | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-073，回滚窗口 48h，登记于第 73 批 |
| img-74 | 74 | d43c5e598d4cb687 | 188 | fixture | 21 | 0 | 发布单截图：编号 AB-074，主值班 ops-7，登记于第 74 批 |
| img-75 | 75 | 05c7df287fca10ee | 188 | fixture | 21 | 0 | 值班表截图：编号 AB-075，版本 v2.3.1，登记于第 75 批 |
| img-76 | 76 | fddaced2a94f5226 | 189 | fixture | 19 | 0 | 告警单截图：编号 AB-076，状态 待审批，登记于第 76 批 |
| img-77 | 77 | 4bd4853bc157d630 | 188 | fixture | 20 | 0 | 回滚单截图：编号 AB-077，备份 ops-9，登记于第 77 批 |
| img-78 | 78 | 3b94689dd05944e3 | 188 | fixture | 23 | 0 | 发布检查单截图：编号 AB-078，告警编号 ALT-77，登记于第 78 批 |
| img-79 | 79 | a3137c06b3d6f92c | 188 | fixture | 20 | 0 | 监控面板截图：编号 AB-079，灰度批次 12，登记于第 79 批 |
| img-80 | 80 | b2166d62f2e023c2 | 187 | fixture | 21 | 0 | 发布单截图：编号 AB-080，备份窗口 11-30，登记于第 80 批 |
| img-81 | 81 | a144705ac9960d50 | 189 | fixture | 20 | 0 | 值班表截图：编号 AB-081，回滚窗口 48h，登记于第 81 批 |
| img-82 | 82 | 221a294136fd0aba | 189 | fixture | 21 | 0 | 告警单截图：编号 AB-082，主值班 ops-7，登记于第 82 批 |
| img-83 | 83 | 65e5f49ee51591cc | 189 | fixture | 21 | 0 | 回滚单截图：编号 AB-083，版本 v2.3.1，登记于第 83 批 |
| img-84 | 84 | 3d715860ce1f7692 | 188 | fixture | 20 | 0 | 发布检查单截图：编号 AB-084，状态 待审批，登记于第 84 批 |
| img-85 | 85 | 2d61a31c868b5438 | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-085，备份 ops-9，登记于第 85 批 |
| img-86 | 86 | ecbe74b0789a1d7e | 188 | fixture | 22 | 0 | 发布单截图：编号 AB-086，告警编号 ALT-77，登记于第 86 批 |
| img-87 | 87 | 1cc24e1d40bb022d | 188 | fixture | 19 | 0 | 值班表截图：编号 AB-087，灰度批次 12，登记于第 87 批 |
| img-88 | 88 | 1ed3b3c3cbbafd59 | 188 | fixture | 21 | 0 | 告警单截图：编号 AB-088，备份窗口 11-30，登记于第 88 批 |
| img-89 | 89 | 1cdf5b0e4ff55301 | 188 | fixture | 20 | 0 | 回滚单截图：编号 AB-089，回滚窗口 48h，登记于第 89 批 |
| img-90 | 90 | 19478d2c493e715c | 187 | fixture | 22 | 0 | 发布检查单截图：编号 AB-090，主值班 ops-7，登记于第 90 批 |
| img-91 | 91 | 00155cd5ae41e440 | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-091，版本 v2.3.1，登记于第 91 批 |
| img-92 | 92 | 0f9e792d712314b9 | 189 | fixture | 19 | 0 | 发布单截图：编号 AB-092，状态 待审批，登记于第 92 批 |
| img-93 | 93 | 3730f36a51ad33bc | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-093，备份 ops-9，登记于第 93 批 |
| img-94 | 94 | 6bcefd52cc7f1180 | 189 | fixture | 22 | 0 | 告警单截图：编号 AB-094，告警编号 ALT-77，登记于第 94 批 |
| img-95 | 95 | 371cd38d2ddb8da4 | 189 | fixture | 19 | 0 | 回滚单截图：编号 AB-095，灰度批次 12，登记于第 95 批 |
| img-96 | 96 | 48b8ba96cb805645 | 189 | fixture | 22 | 0 | 发布检查单截图：编号 AB-096，备份窗口 11-30，登记于第 96 批 |
| img-97 | 97 | f0550f8c7ed442fd | 189 | fixture | 21 | 1 | 监控面板截图：编号 AB-097，回滚窗口 48h，登记于第 97 批 |
| img-98 | 98 | 2690ee01a691b21f | 189 | fixture | 21 | 0 | 发布单截图：编号 AB-098，主值班 ops-7，登记于第 98 批 |
| img-99 | 99 | 00ffe08d095d8cff | 188 | fixture | 21 | 0 | 值班表截图：编号 AB-099，版本 v2.3.1，登记于第 99 批 |
| img-100 | 100 | c8bf9dbedaa7086e | 186 | fixture | 19 | 0 | 告警单截图：编号 AB-100，状态 待审批，登记于第 100 批 |
| img-101 | 101 | 71f6c69ef5a752a3 | 189 | fixture | 21 | 0 | 回滚单截图：编号 AB-101，备份 ops-9，登记于第 101 批 |
| img-102 | 102 | 9f1f4e0100ad5def | 188 | fixture | 24 | 0 | 发布检查单截图：编号 AB-102，告警编号 ALT-77，登记于第 102 批 |
| img-103 | 103 | d0407fbe4fab5a7c | 188 | fixture | 21 | 0 | 监控面板截图：编号 AB-103，灰度批次 12，登记于第 103 批 |
| img-104 | 104 | ac29acb88abe8c97 | 188 | fixture | 22 | 0 | 发布单截图：编号 AB-104，备份窗口 11-30，登记于第 104 批 |
| img-105 | 105 | ea1099e3fc502d77 | 188 | fixture | 21 | 0 | 值班表截图：编号 AB-105，回滚窗口 48h，登记于第 105 批 |
| img-106 | 106 | 6ffb2fdad1e1391a | 189 | fixture | 21 | 0 | 告警单截图：编号 AB-106，主值班 ops-7，登记于第 106 批 |
| img-107 | 107 | 611aed59dfc23748 | 189 | fixture | 21 | 0 | 回滚单截图：编号 AB-107，版本 v2.3.1，登记于第 107 批 |
| img-108 | 108 | 42c95a4ca3e1f4c8 | 189 | fixture | 21 | 0 | 发布检查单截图：编号 AB-108，状态 待审批，登记于第 108 批 |
| img-109 | 109 | 84b122227d3aea49 | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-109，备份 ops-9，登记于第 109 批 |
| img-110 | 110 | 57079280d7fd4f0a | 188 | fixture | 22 | 0 | 发布单截图：编号 AB-110，告警编号 ALT-77，登记于第 110 批 |
| img-111 | 111 | 5b56673baf5c96ab | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-111，灰度批次 12，登记于第 111 批 |
| img-112 | 112 | ce5cedbfb638009a | 188 | fixture | 22 | 0 | 告警单截图：编号 AB-112，备份窗口 11-30，登记于第 112 批 |
| img-113 | 113 | 2363a7103c2acfa0 | 189 | fixture | 21 | 0 | 回滚单截图：编号 AB-113，回滚窗口 48h，登记于第 113 批 |
| img-114 | 114 | 1778533a51c78435 | 189 | fixture | 22 | 0 | 发布检查单截图：编号 AB-114，主值班 ops-7，登记于第 114 批 |
| img-115 | 115 | 7338272bbf65a416 | 189 | fixture | 22 | 0 | 监控面板截图：编号 AB-115，版本 v2.3.1，登记于第 115 批 |
| img-116 | 116 | dcf0241bdfc99fa0 | 189 | fixture | 19 | 0 | 发布单截图：编号 AB-116，状态 待审批，登记于第 116 批 |
| img-117 | 117 | d081fdbeacc3a7d7 | 189 | fixture | 21 | 0 | 值班表截图：编号 AB-117，备份 ops-9，登记于第 117 批 |
| img-118 | 118 | 788337d5b36f487d | 188 | fixture | 22 | 0 | 告警单截图：编号 AB-118，告警编号 ALT-77，登记于第 118 批 |
| img-119 | 119 | 93ae0edb3b4eb694 | 188 | fixture | 20 | 0 | 回滚单截图：编号 AB-119，灰度批次 12，登记于第 119 批 |
| img-120 | 120 | 79d6ce5db682905a | 183 | fixture | 23 | 0 | 发布检查单截图：编号 AB-120，备份窗口 11-30，登记于第 120 批 |

原图回看合计 1 次（按语义表转述 0 次）；细读/转述文本仅当轮注入、用完丢弃（不写回 B/history）；相同 sha256 的图复用同一摘要。

## 图片库检索（分类目录 / 类内检索 / 全库检索；仅本轮）

| 轮 | 方式 | 分类 | 查询 | 库内张数 | 扫描行 | 命中/类数 | 展开 | tokens / 上限 | 前几条/类 |
|---|---|---|---|---|---|---|---|---|---|
| 121 | cats | - |  | 120 | 0 | 3 | 0 | 99 / 120 | 发布, 值班, 告警 |
| 122 | cat_search | 值班 | 值班 | 120 | 45 | 2 | 3 | 159 / 160 | #117 img-117, #114 img-114 |
| 123 | cat_search | 发布 | 回滚窗口 48h | 120 | 50 | 2 | 3 | 156 / 160 | #113 img-113, #97 img-97 |
| 124 | cat_list | 告警 |  | 120 | 25 | 2 | 3 | 124 / 160 | #118 img-118, #112 img-112 |
| 125 | search | - | 回滚窗口 48h | 120 | 120 | 2 | 3 | 141 / 160 | #113 img-113, #105 img-105 |

检索只查图库语义表（确定性关键词命中，不是语义向量）；结果仅本轮注入、不写入 history；先 `mode=cats` 看分类目录，再 `cat=<类>` 只读那一类，避免一次把整库带进上下文；命中行里的 [id] 可直接拿去 image_probe 回看（原图已清理则按表转述）。

## 每 100 轮成本（simulated）

| 区间 | prompt | completion | cached | 折叠次数 |
|---|---|---|---|---|
| 1–100 | 43192 | 200 | 0 | 195 |
| 101–127 | 13940 | 814 | 0 | 51 |
