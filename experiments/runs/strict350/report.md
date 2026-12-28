# 千轮实验报告（最小 harness v1.8）

> **警告：本报告为 MOCK / SIMULATED 模式。** usage 为估算（usage_source=simulated），cached 为 MISSING（未模拟命中），api_prompt_tokens 为 MISSING。**只证明管道与数据格式，不构成真实 API 证明。**

- 会话：`conv-b0be92e8298b`，已完成 0 轮，初始 cap=350，当前 cap=350（硬顶 700），card_cap=auto，停止原因：cap_too_tight_for_compaction
- 模型：`mock`；脚本 hash：`7cb6e0838b94fda9`；降级策略：`stop`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 0 条 / 证据账 1 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 0 条 / 0 次压缩事件；Guard 拦截：1；cap 升级：0
- 标定：samples=0（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'-': 1}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=0，completion=0，cached=0（mock 下 cached 恒 0，不代表真实命中）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ? | 216 | None | MISSING | MISSING | 350 | None | - | - | MISSING | - | - |
