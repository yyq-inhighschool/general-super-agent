# 千轮实验报告（最小 harness v1.8）

- 会话：`conv-b0be92e8298b`，已完成 2 轮，初始 cap=8000，当前 cap=8000（硬顶 16000），card_cap=auto，停止原因：无
- 模型：`mimo-v2.6-flash`；脚本 hash：`6ee27d46578c899b`；降级策略：`stop`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 1 条 / 证据账 4 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 0 条 / 0 次压缩事件；Guard 拦截：0；cap 升级：0
- 标定：samples=2（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 1}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 失败/重试请求：0 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=312，completion=132，cached=64（真实 API usage）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | seed | 139 | 139 | 111 | -20.1 | 8000 | 0 | none | 1 | 0 | first | - |
| 2 | ledger | 260 | 260 | 201 | -22.7 | 8000 | 0 | none | 29 | 64 | extend | - |
