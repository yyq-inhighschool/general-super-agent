# 千轮实验报告（最小 harness v1.5）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 126 轮，初始 cap=800，当前 cap=800（硬顶 1600），card_cap=auto，停止原因：无
- 模型：`mock`；脚本 hash：`4c83a24e2ca91fa8`；降级策略：`stop`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 232 条 / 证据账 252 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 246 条 / 37 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 88, 'rebuild': 37}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 图片：120 张入账（文字摘要进上下文，原图字节不进请求）；原图回看 1 次（整 run 上限 8）；摘要上限 80 tokens / 单次细读上限 200 tokens
- 图片库：120 张（blob 合计 22592 字节，常驻磁盘、不占上下文）；关键词检索 3 次（仅 image_find 轮，块 ≤ 160 tokens、top-5）
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=56267，completion=690，cached=0（mock 下 cached 恒 0，不代表真实命中）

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
| 100 | image | 588 | 588 | MISSING | MISSING | 800 | 0 | below_gate | 115 | MISSING | extend | - |
| 101 | image | 663 | 364 | MISSING | MISSING | 800 | 8 | econ_gate | 115 | MISSING | rebuild | - |
| 102 | image | 443 | 443 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 103 | image | 518 | 518 | MISSING | MISSING | 800 | 0 | none | 115 | MISSING | extend | - |
| 104 | image | 596 | 596 | MISSING | MISSING | 800 | 0 | below_gate | 115 | MISSING | extend | - |
| 105 | image | 671 | 671 | MISSING | MISSING | 800 | 0 | below_gate | 115 | MISSING | extend | - |
| 106 | image | 747 | 362 | MISSING | MISSING | 800 | 10 | cap_hard | 111 | MISSING | rebuild | - |
| 107 | image | 438 | 438 | MISSING | MISSING | 800 | 0 | none | 111 | MISSING | extend | - |
| 108 | image | 514 | 514 | MISSING | MISSING | 800 | 0 | none | 111 | MISSING | extend | - |
| 109 | image | 590 | 590 | MISSING | MISSING | 800 | 0 | below_gate | 111 | MISSING | extend | - |
| 110 | image | 667 | 667 | MISSING | MISSING | 800 | 0 | below_gate | 111 | MISSING | extend | - |
| 111 | image | 743 | 364 | MISSING | MISSING | 800 | 10 | cap_hard | 112 | MISSING | rebuild | - |
| 112 | image | 441 | 441 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 113 | image | 516 | 516 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 114 | image | 593 | 593 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 115 | image | 671 | 671 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 116 | image | 745 | 362 | MISSING | MISSING | 800 | 10 | cap_hard | 112 | MISSING | rebuild | - |
| 117 | image | 438 | 438 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 118 | image | 515 | 515 | MISSING | MISSING | 800 | 0 | none | 112 | MISSING | extend | - |
| 119 | image | 591 | 591 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 120 | image | 669 | 669 | MISSING | MISSING | 800 | 0 | below_gate | 112 | MISSING | extend | - |
| 121 | image_find | 801 | 369 | MISSING | MISSING | 800 | 12 | cap_hard | 137 | MISSING | rebuild | - |
| 122 | image_find | 508 | 508 | MISSING | MISSING | 800 | 0 | none | 137 | MISSING | extend | - |
| 123 | image_find | 698 | 698 | MISSING | MISSING | 800 | 0 | below_gate | 137 | MISSING | extend | - |
| 124 | image_find | 730 | 259 | MISSING | MISSING | 800 | 7 | cap_hard | 145 | MISSING | rebuild | - |
| 125 | image_probe | 353 | 353 | MISSING | MISSING | 800 | 0 | none | 145 | MISSING | extend | - |
| 126 | text | 340 | 340 | MISSING | MISSING | 800 | 0 | none | 145 | MISSING | extend | - |

## 图片账本（摘要常驻 / 原图按需）

| id | 首见轮 | sha256 | 字节 | 摘要来源 | 摘要 tokens | 回看次数 | 摘要 |
|---|---|---|---|---|---|---|---|
| img-1 | 1 | 7e427e1e7c1cf62d | 187 | fixture | 20 | 0 | 监控面板截图：编号 AB-001，回滚窗口 48h，登记于第 1 批 |
| img-2 | 2 | 11a8c02aa6771779 | 187 | fixture | 20 | 0 | 发布单截图：编号 AB-002，主值班 ops-7，登记于第 2 批 |
| img-3 | 3 | 7ded18c48ad9eab5 | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-003，版本 v2.3.1，登记于第 3 批 |
| img-4 | 4 | 0d91aec6dd2925cc | 188 | fixture | 18 | 0 | 告警单截图：编号 AB-004，状态 待审批，登记于第 4 批 |
| img-5 | 5 | c5e6c0f50aad06ab | 189 | fixture | 19 | 0 | 回滚单截图：编号 AB-005，备份 ops-9，登记于第 5 批 |
| img-6 | 6 | b977bbaf00d6777e | 189 | fixture | 22 | 0 | 发布检查单截图：编号 AB-006，告警编号 ALT-77，登记于第 6 批 |
| img-7 | 7 | 4bdbc1418c976c4c | 189 | fixture | 19 | 0 | 监控面板截图：编号 AB-007，灰度批次 12，登记于第 7 批 |
| img-8 | 8 | b4a416610af721a0 | 189 | fixture | 21 | 0 | 发布单截图：编号 AB-008，备份窗口 11-30，登记于第 8 批 |
| img-9 | 9 | fe76f12d493b6e68 | 189 | fixture | 19 | 0 | 值班表截图：编号 AB-009，回滚窗口 48h，登记于第 9 批 |
| img-10 | 10 | b750efb05b5155a5 | 188 | fixture | 21 | 0 | 告警单截图：编号 AB-010，主值班 ops-7，登记于第 10 批 |
| img-11 | 11 | 7040dce5873911af | 188 | fixture | 21 | 0 | 回滚单截图：编号 AB-011，版本 v2.3.1，登记于第 11 批 |
| img-12 | 12 | 76228df6a346a76c | 188 | fixture | 20 | 0 | 发布检查单截图：编号 AB-012，状态 待审批，登记于第 12 批 |
| img-13 | 13 | c512a843415b57a9 | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-013，备份 ops-9，登记于第 13 批 |
| img-14 | 14 | 36f9e0ab79355b9f | 189 | fixture | 22 | 0 | 发布单截图：编号 AB-014，告警编号 ALT-77，登记于第 14 批 |
| img-15 | 15 | a193861b40c145b9 | 189 | fixture | 19 | 0 | 值班表截图：编号 AB-015，灰度批次 12，登记于第 15 批 |
| img-16 | 16 | f72b65c9bcaf18d5 | 189 | fixture | 21 | 0 | 告警单截图：编号 AB-016，备份窗口 11-30，登记于第 16 批 |
| img-17 | 17 | 1e0ac6a440c56d0b | 189 | fixture | 20 | 0 | 回滚单截图：编号 AB-017，回滚窗口 48h，登记于第 17 批 |
| img-18 | 18 | 95697472eefff57c | 188 | fixture | 22 | 0 | 发布检查单截图：编号 AB-018，主值班 ops-7，登记于第 18 批 |
| img-19 | 19 | 4d5e4aefdfd11ab8 | 188 | fixture | 21 | 0 | 监控面板截图：编号 AB-019，版本 v2.3.1，登记于第 19 批 |
| img-20 | 20 | 2d161416421908c0 | 186 | fixture | 19 | 0 | 发布单截图：编号 AB-020，状态 待审批，登记于第 20 批 |
| img-21 | 21 | be9c0c25d87693f9 | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-021，备份 ops-9，登记于第 21 批 |
| img-22 | 22 | 47b96d2c6a76e840 | 188 | fixture | 22 | 0 | 告警单截图：编号 AB-022，告警编号 ALT-77，登记于第 22 批 |
| img-23 | 23 | fde7f9b5e066d4fa | 188 | fixture | 19 | 0 | 回滚单截图：编号 AB-023，灰度批次 12，登记于第 23 批 |
| img-24 | 24 | 0c7858451c107602 | 189 | fixture | 22 | 0 | 发布检查单截图：编号 AB-024，备份窗口 11-30，登记于第 24 批 |
| img-25 | 25 | a7b25baa29c90d66 | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-025，回滚窗口 48h，登记于第 25 批 |
| img-26 | 26 | 003582bfc0fdfad9 | 189 | fixture | 21 | 0 | 发布单截图：编号 AB-026，主值班 ops-7，登记于第 26 批 |
| img-27 | 27 | eeb9e7d4d4f884c9 | 189 | fixture | 21 | 0 | 值班表截图：编号 AB-027，版本 v2.3.1，登记于第 27 批 |
| img-28 | 28 | d2297ec19f7c53b0 | 188 | fixture | 19 | 0 | 告警单截图：编号 AB-028，状态 待审批，登记于第 28 批 |
| img-29 | 29 | f73321e50b8eed13 | 188 | fixture | 20 | 0 | 回滚单截图：编号 AB-029，备份 ops-9，登记于第 29 批 |
| img-30 | 30 | 424e4f66aa6ccbeb | 187 | fixture | 23 | 0 | 发布检查单截图：编号 AB-030，告警编号 ALT-77，登记于第 30 批 |
| img-31 | 31 | 7e7d47da858eea65 | 189 | fixture | 20 | 0 | 监控面板截图：编号 AB-031，灰度批次 12，登记于第 31 批 |
| img-32 | 32 | e1c527b65e76da64 | 189 | fixture | 21 | 0 | 发布单截图：编号 AB-032，备份窗口 11-30，登记于第 32 批 |
| img-33 | 33 | 8ac2a9cebaa370a5 | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-033，回滚窗口 48h，登记于第 33 批 |
| img-34 | 34 | 0c464969983329e3 | 188 | fixture | 21 | 0 | 告警单截图：编号 AB-034，主值班 ops-7，登记于第 34 批 |
| img-35 | 35 | bd81e507bc284b99 | 188 | fixture | 21 | 0 | 回滚单截图：编号 AB-035，版本 v2.3.1，登记于第 35 批 |
| img-36 | 36 | 152882d18bec1881 | 188 | fixture | 20 | 0 | 发布检查单截图：编号 AB-036，状态 待审批，登记于第 36 批 |
| img-37 | 37 | d0874d70560ef5da | 188 | fixture | 21 | 0 | 监控面板截图：编号 AB-037，备份 ops-9，登记于第 37 批 |
| img-38 | 38 | 6e80160319371cc4 | 188 | fixture | 22 | 0 | 发布单截图：编号 AB-038，告警编号 ALT-77，登记于第 38 批 |
| img-39 | 39 | 32b25e35912fc218 | 188 | fixture | 19 | 0 | 值班表截图：编号 AB-039，灰度批次 12，登记于第 39 批 |
| img-40 | 40 | 781ae4abc5dc2cfc | 187 | fixture | 21 | 0 | 告警单截图：编号 AB-040，备份窗口 11-30，登记于第 40 批 |
| img-41 | 41 | 4194edae15075cf3 | 189 | fixture | 20 | 0 | 回滚单截图：编号 AB-041，回滚窗口 48h，登记于第 41 批 |
| img-42 | 42 | 72826a0ebdd65966 | 189 | fixture | 22 | 0 | 发布检查单截图：编号 AB-042，主值班 ops-7，登记于第 42 批 |
| img-43 | 43 | 96baf4d6dd83f65d | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-043，版本 v2.3.1，登记于第 43 批 |
| img-44 | 44 | 09438580c63fd0d7 | 188 | fixture | 19 | 0 | 发布单截图：编号 AB-044，状态 待审批，登记于第 44 批 |
| img-45 | 45 | 0c0e96258d908131 | 188 | fixture | 20 | 0 | 值班表截图：编号 AB-045，备份 ops-9，登记于第 45 批 |
| img-46 | 46 | 7298856d7980afd2 | 189 | fixture | 22 | 0 | 告警单截图：编号 AB-046，告警编号 ALT-77，登记于第 46 批 |
| img-47 | 47 | de7f324211b5bd0e | 188 | fixture | 19 | 0 | 回滚单截图：编号 AB-047，灰度批次 12，登记于第 47 批 |
| img-48 | 48 | f7d08d9d8cc8d6fe | 189 | fixture | 22 | 0 | 发布检查单截图：编号 AB-048，备份窗口 11-30，登记于第 48 批 |
| img-49 | 49 | e7a156061b13453e | 189 | fixture | 21 | 0 | 监控面板截图：编号 AB-049，回滚窗口 48h，登记于第 49 批 |
| img-50 | 50 | 9eda3663205f5d7b | 189 | fixture | 21 | 0 | 发布单截图：编号 AB-050，主值班 ops-7，登记于第 50 批 |
| img-51 | 51 | 20ee30f0df03cbb1 | 189 | fixture | 21 | 0 | 值班表截图：编号 AB-051，版本 v2.3.1，登记于第 51 批 |
| img-52 | 52 | 410c27b98bbb0ee7 | 188 | fixture | 19 | 0 | 告警单截图：编号 AB-052，状态 待审批，登记于第 52 批 |
| img-53 | 53 | ee2f4a3488ca6908 | 188 | fixture | 20 | 0 | 回滚单截图：编号 AB-053，备份 ops-9，登记于第 53 批 |
| img-54 | 54 | 031232381da5ec72 | 188 | fixture | 23 | 0 | 发布检查单截图：编号 AB-054，告警编号 ALT-77，登记于第 54 批 |
| img-55 | 55 | a65c0d831287349d | 188 | fixture | 20 | 0 | 监控面板截图：编号 AB-055，灰度批次 12，登记于第 55 批 |
| img-56 | 56 | c65b1921fad89604 | 188 | fixture | 21 | 0 | 发布单截图：编号 AB-056，备份窗口 11-30，登记于第 56 批 |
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

原图回看合计 1 次；细读文本仅当轮注入、用完丢弃（不写回 B/history）；相同 sha256 的图复用同一摘要。

## 图片库检索（按关键词找旧图；仅本轮）

| 轮 | 查询 | 库内张数 | 命中 | 展开 | tokens / 上限 | 前几条命中 |
|---|---|---|---|---|---|---|
| 121 | AB-097 | 120 | 1 | 0 | 106 / 160 | #97 img-97 |
| 122 | #42 | 120 | 1 | 0 | 107 / 160 | #42 img-42 |
| 123 | 回滚窗口 48h | 120 | 2 | 3 | 155 / 160 | #113 img-113, #105 img-105 |
| 124 | 火星探测计划 | 120 | 0 | 0 | 0 / 160 | no_hit |

检索只查图库摘要（确定性关键词命中，不是语义向量）；结果仅本轮注入、不写入 history；命中行里的 [id] 可直接拿去 image_probe 回看原图。

## 每 100 轮成本（simulated）

| 区间 | prompt | completion | cached | 折叠次数 |
|---|---|---|---|---|
| 1–100 | 43417 | 200 | 0 | 189 |
| 101–126 | 12850 | 490 | 0 | 57 |
