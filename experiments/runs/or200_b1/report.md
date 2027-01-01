# 千轮实验报告（最小 harness v1.8）

- 会话：`conv-b0be92e8298b`，已完成 8 轮，初始 cap=8000，当前 cap=8000（硬顶 16000），card_cap=auto，停止原因：provider_failed
- 模型：`z-ai/glm-5.3:free`；脚本 hash：`90c67f23cf85b357`；降级策略：`stop`
- 分词器：`char`；状态卡锚定：未锚定 0 行，拒入 0 次（anchor 账 1 条 / 证据账 12 条）
- 超限次数（本地 sent > limit）：**0**；真实 API 超 cap：**0**；折叠 0 条 / 0 次压缩事件；Guard 拦截：1；cap 升级：0
- 停发事件（已入账，`events.jsonl` 中 `guard_ok=false`）：T9 provider_failed
- 标定：samples=8（<10 不生效，窗口 50），rolling max_ratio=1.0，历史最大=1.0，margin=0.1
- AB 前缀连续性：{'first': 1, 'extend': 7}（`rebuild` 次 ≈ 前缀重建次数，缓存会在这里断；`extend` 应占绝大多数）
- 回查片段硬上限：500 tokens；untrusted 标记：是
- 失败/重试请求：4 次（**未纳入预算**；若供应商对这些请求计费，实际成本会高于报告累计值）
- 累计 tokens：prompt=2243，completion=3482，cached=896（真实 API usage）

## 逐轮曲线

| 轮 | 类型 | raw | 本地sent | API prompt | 偏差% | cap | 折叠 | 触发 | 状态卡 | cached | AB | 降级 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | seed | 139 | 139 | 108 | -22.3 | 8000 | 0 | none | 1 | 0 | first | - |
| 2 | ledger | 205 | 205 | 167 | -18.5 | 8000 | 0 | none | 29 | 0 | extend | - |
| 3 | ledger | 242 | 242 | 197 | -18.6 | 8000 | 0 | none | 29 | 0 | extend | - |
| 4 | ledger | 283 | 283 | 229 | -19.1 | 8000 | 0 | none | 29 | 0 | extend | - |
| 5 | ledger | 324 | 324 | 261 | -19.4 | 8000 | 0 | none | 29 | 128 | extend | - |
| 6 | ledger | 363 | 363 | 292 | -19.6 | 8000 | 0 | none | 29 | 128 | extend | - |
| 7 | ledger | 609 | 609 | 479 | -21.3 | 8000 | 0 | none | 29 | 256 | extend | - |
| 8 | ledger | 648 | 648 | 510 | -21.3 | 8000 | 0 | none | 29 | 384 | extend | - |
