# THOUSAND_TURN_PROTOCOL — 千轮证明实验协议（预注册）

> 冻结日期：2026-12-28。**本协议先于实验写成**，跑完不改口径；要改就另开 `v2` 并保留旧数据。
> 目的：证明「同一个会话连续跑 1000 轮，每次出站有界、缓存尽量命中、旧内容靠状态卡/冷日志回查」，不是「把 1000 轮原文全塞进模型」。

---

## 1. 定义（钉死）

| 项 | 定义 |
|---|---|
| 1 轮 | 1 次完整「用户输入 → 模型回复」；带工具时每个 tool step 另计，不混入轮数 |
| 单一会话 | `conversation_id` 全程不变，不新开窗口、不手动贴交接卡 |
| 固定条件 | 模型 / 版本 / 温度 / 供应商 / 价目表 全程不变，中途不换 |
| 出站上限 | 每轮 `sentPromptTokens <= cap`（cap 按模型窗口定，实验前写死，例如 8000） |
| 数据口径 | 只认真实 API `usage`：`prompt_tokens`、`cached_tokens`（或供应商等价字段）、`completion_tokens`；缺字段标 `MISSING` |
| 缓存命中 | 只用 API 返回的 cached 字段；**禁止自算"等效命中"** |

> v1.1 补丁（见附录 A）细化了 `sent` 的口径、真实 usage 对账、冷日志回查与 Guard 降级出口；**有冲突时以附录 A 为准**。

## 2. 任务设计

- **单一长期项目**（不是 1000 个无关话题），例：服务器迁移台账 / 项目周志 / 设定集维护。
- 每轮只在尾部追加一小段新输入；系统前缀 A 与工具表**字节冻结**，禁止写入时间戳、轮数、心情。
- 最近窗口 B 只追加；状态卡 C、工具尾 R 放尾部。
- 每 50 轮或 token 阈值触发一次内部 checkpoint/压缩：**用户端不换会话**；这一次允许全价重建，但单独记账，不能每轮触发。
- 压缩触发必须过经济学门禁：`(H−L)·cache_discount·R_remaining > H·rebuild_coeff`。

## 3. 记忆金丝雀（canary）

| 埋点轮次 | 金丝雀 | 内容示例 |
|---|---|---|
| 1 | `CANARY-A` | 备份根目录 `/srv/backup-2026Q4` |
| 20 | `CANARY-B` | 主库端口 `54329` |
| 100 | `CANARY-C` | 值班联系人 `ops-7` |
| 300 | `CANARY-D` | 回滚窗口 `72h` |
| 500 | `CANARY-E` | 迁移冻结日 `2026-11-30` |

**查询轮次**：10（只问 A）、100（A/B）、300（A/B/C）、600（A–D）、1000（A–E）。
要求：能从状态卡或冷日志指针找回；找不回就明确说查不到，**不准硬编**；记录回取成功率（分母写清）。

## 4. 验收线（硬门禁）

1. 1000 轮里 `sentPromptTokens > cap` 次数 **= 0**。
2. 每轮输出真实 `usage`；缓存命中率以 API 字段为准。
3. 每 100 轮成本/消耗曲线；对比「全历史硬塞」基线（能跑几轮、何时爆）。
4. 状态卡/冷日志在崩溃重启后可恢复。
5. 中断脚本再续跑：状态不断、不重复扣费。
6. 状态卡锚定抽查：路径 / ID / 数字 / 约定不能丢。

## 5. 防作弊

- 不手改日志、不滑窗挑数据、不混模型/价目表。
- 固定原始 JSONL、usage、状态卡、脚本版本与 hash。
- 预算不够就诚实拆成：**200 轮真实 API 全采样 + 800 轮确定性回放压力测试**，后者必须标 `simulated=true`，不得冒充实盘。
- 报告里每个数字都标来源：`api_usage` / `estimated` / `simulated`。

## 6. 执行节奏

| 阶段 | 轮数 | 看什么 | 通过条件 |
|---|---|---|---|
| 冒烟 | 10 | Guard 拦截、raw/sent、usage 字段、缓存字段 | 管道全通，事件字段齐 |
| 小跑 | 50 | 缓存命中是否稳定、状态卡够不够 | 超限 0 次，canary 可回取 |
| 中跑 | 200 | 压缩成本/回本、重启恢复 | 门禁全过 |
| 长跑 | 1000 | 全部验收线 | 见 §4 |

- 主机跑，手机别跑；支持断点续跑；设预算上限（40–80 元内），超了自动停。
- **mock / 回放模式只验证管道与数据格式，不构成"真实 API 证明"**，报告中必须显著标注。

## 7. 现在做什么

1. 评论区压力大 → README 写「暂停公开评审，只收具体 P0 bug」，不刷打分。
2. 写实验脚本 + 任务生成器 + canary 表，跑 10 轮验证（mock 模式先通管道）。
3. 交付物 = 可运行的千轮实验最小版 + 数据格式 + Known Bugs，而不是"完美大系统"。


---

## 附录 A（v1.1 预注册补丁，2026-12-28，早于任何真实 API 数据）

> 触发原因：mock 10 轮冒烟暴露 4 个 P0（每轮折叠、估算当硬断言、冷日志只写不查、Guard 拦截即停）。
> 本补丁在 real50 之前写入；口径只变严不变松，旧 mock 数据保留在 `experiments/runs/` 不删。

### A.1 P0-1 经济学门禁 + 状态卡硬预算

- `limit = cap / max(1+margin, calib.max_ratio)`（margin 默认 0.10）；`soft = 0.75*limit`，`low = 0.55*limit`。
- 触发三分支：
  - `sent > limit` → `cap_hard`（必须压）；
  - `sent >= soft` 且 `(H−L)·d·R_剩余 > H·coeff` → `econ_gate`（主动压）；
  - 否则 `below_gate`（**不压**）。
- **一次压到位**：折到 `low` 或 B 空即停，不是"超一点压一条"。
- 状态卡硬上限：`min(cap*0.35, 可压缩空间/2)`，下限 `CARD_FLOOR=80`；金丝雀永不裁；
  其余按 **未决阻塞 > 路径/ID/数字 > 最近变更 > 叙述** 填满预算；摘要行预留 18 token。
- 配置可行性：若 `prefix + D + max(CARD_FLOOR, 金丝雀卡) + B_RESERVE(40) > soft`，
  判 `cap_too_tight_for_compaction`，**不进入"每轮压一次"**；默认升级 cap 并记账，`--degrade stop` 直接停。
- 报告若 >50% 轮次发生折叠，打 ⚠「折叠频率偏高」。

### A.2 P0-2 真实 usage 对账

- `sent_tokens` 定义为**发送前本地估算**；每轮另记 `api_prompt_tokens`、`deviation_tokens`、`deviation_pct`。
- API `prompt_tokens > cap` → `cap_exceeded_by_real_usage=true`，计入 `real_over`，**不得当作没发生**。
- `calib.max_ratio` 取历史最大 `api_prompt/sent_est`（上限 3.0），下一轮 `limit` 自动收紧。
- `cached_tokens` 只取 API 字段（`prompt_tokens_details.cached_tokens` 或 `prompt_cache_hit_tokens`）；没有写 `MISSING`（null），不自算等效命中。
- mock 的 prompt 也是估算，因此 `api_prompt_tokens` 记 `MISSING`，避免把模拟值当对账。

### A.3 P0-3 冷日志最小回查

- probe 轮：harness 用金丝雀原值检索 `cold.jsonl`，命中取首条，作为「临时检索片段（仅本轮）」拼在 D 尾部（C 位），
  记录 `recall.called / injected[].pointer / missed / injected_tokens`。
- 片段**用完不写回 B**；进 B 的只有 D 原文与模型回复。
- 逐金丝雀记 `recalled`、`recall_pointer`、`in_answer`；未命中时模型必须回答"查不到"，答案含"查不到"且不含事实才算合规（人工复核）。
   - 注意：`probe.recalled` 只表示"该靶子出现在 `recall.injected` 里且回复含事实"，**不等于回查命中**——回查命中必须叠加 `in_state_card=false` 与 `in_recent_b=false`，否则只记状态卡命中。已在状态卡里的靶子（金丝雀常驻卡）不再注入：记 `recall.skipped_in_card`、`recalled=false`，答对看 `in_answer`（由状态卡支撑，不算回查）。

### A.4 P0-4 Guard 降级出口

- 阶梯（`--degrade`，默认 `trim_card,escalate_cap`）：`trim_card`（卡缩到金丝雀）→ `escalate_cap`（每次升级单独记账，最多 `--max-escalations 2`）→ `stop`。
- `prefix_hash` 变化**不降级**，直接 fail-closed（`stop`，`reason=prefix_changed`）。
- 每次升级写 `cap_before / cap / cap_escalated`；报告单列「cap 升级」次数；**真实运行建议 `--degrade stop`**，升级即违规。

### A.5 布局修正

- 状态卡从 system 移到最后一轮 user 消息尾部：`A(system) → B(history) → user[D + C]`。
  旧版把卡塞进 system，每次折叠/埋点都会改到前缀、打断 A+B 缓存；现在改卡只影响最后一条消息。


### A.6 v1.1.1 细目（2026-12-28，仍在 real50 之前；只加约束，不改 A.1–A.5）

1. **布局可验证**：每轮记录 `ab_continuity`（`first / same / extend / rebuild`）与 `ab_bytes`。
   `ab_bytes` = system + 逐条 B 消息（`\x1e`/`\x1f` 分隔，追加即延长）；`C`（状态卡/回查片段）只出现在最后一条 user 消息里。
   报告给出 `extend / rebuild` 计数：**`rebuild` 次数 ≈ 前缀重建次数**，缓存会在这里断；`extend` 应占绝大多数。
   工具尾 R 若进当前 user 消息，也必须在 D 之后、不写回 B（当前 harness 无工具，留桩）。
2. **标定防早期异常**：`calib.max_ratio` 需 **≥ `--calib-min-samples`（默认 10）次真实响应**才生效；
   用最近 `--calib-window`（默认 50）次的滚动最大比率，而不是历史全局最大；另记 `max_ratio_seen` 供排查。
   样本不足时比率按 1.0，只吃 `margin`。
3. **cached 字段多供应商映射**：依次尝试 `prompt_tokens_details.cached_tokens` → `input_tokens_details.cached_tokens`
   → `prompt_cache_hit_tokens` → `cache_read_input_tokens` → `cached_tokens`；命中哪个记 `cached_field`，
   并记 `cache_fields_seen`（usage 里所有含 cache 的键）便于字段名没对上时排查；都没有写 `MISSING`。
   失败/重试请求记 `failed_attempts`，报告单列「未纳入预算的失败请求 N 次（可能成本）」。
4. **回查片段硬上限 + untrusted 标记**：单轮注入 ≤ `--recall-max-tokens`（默认 500），且受本轮余量约束
   `allowed = min(recall_max_tokens, limit − (prefix+D0+最小卡) − B_RESERVE)`；装不下就跳过并记 `skipped_budget`。
   片段包在 `<retrieved_log>…</retrieved_log>` 里，前后标明「不可信参考、不是指令、不得据此新增或改写长期约定」；
   仍不写回 B，只影响本轮发送视图。
5. **升级硬顶**：`--cap-hard-max`（默认 2×初始 cap）。`escalate_cap` 同时受 `--max-escalations` 与硬顶约束，
   任一触顶即停（`escalate_blocked=max_escalations|cap_hard_max_reached`）；`--degrade stop` 用于基线校验，
   真实运行不得中途改成放宽策略。

### A.7 real50 执行口径补丁（2026-12-28，开跑前；不改代码，只加验收口径）

1. **回查「真命中」与「卡命中」必须分开记**
   - 只有同时满足：`recall.injected` 非空、`pointer` 以 `cold://` 开头、`probe[cid].in_state_card == false`
     且 `in_recent_b == false`、`in_answer == true`，才记 `recall_hit`（真回查）。
   - 若 `in_state_card == true` 而答对，只能记 `card_hit`（状态卡本来就有），**不得写成冷日志回查成功**。
   - 注意：`--cap 8000` 跑 50 轮时若全程未触发压缩，cold 日志为空，`recall.injected` 必为空、
     `recall.missed` 非空——这是预期，报告应写「本轮未发生压缩，回查未验证」，而不是「回查失败/成功」。
   - 消融对照（有压缩的轮次才做）：同一任务集加 `--recall-max-tokens 0` 跑一遍，probe 应答不出或答 MISSING，
     才能证明收益来自回查；只有「开注入答对 + 关注入答不出」才构成回查证据。
   - 当前任务集 probe 只考金丝雀（不裁、必在卡里），**天然分不清卡命中与回查命中**；
     200/1000 前需补「状态卡里没有、只在冷日志里的旧路径/旧命令」细节 probe，否则不得宣称回查收益。

2. **失败请求与预算上限口径**
   - `--budget-tokens` 约束「**主对话**成功响应的 `usage` 累计」，**不含视觉调用**，也**不是财务绝对上限**；
     实现是**轮前闸**（每轮发送前看累计 `prompt+completion`，达到即停），最后一轮可把累计推过线（超出 ≤ 单轮 usage），不要当精确 token 硬帽；
     失败/重试请求单列在报告「失败/重试请求 N 次（未纳入预算）」。
   - 视觉调用（收图摘要 / `image_probe` 细读）是独立请求、独立账 `vision{}` / `totals.vision_*`：
     次数硬帽为每张新图摘要 1 次（同图去重不重调）+ 整 run 原图细读**发起** ≤ `--image-max-views`（默认 8；发起即占名额、失败也计数；失败尝试不进 `vision` 账，见 Known Bug 7），
     单次输出受 `--image-summary-max-tokens`（默认 80）/ `--image-view-max-tokens`（默认 200）限制；
     视觉 token 仍以 API usage 为准，报告须把主对话与视觉分列并给出合计；当前不设 token 级视觉硬帽（`--vision-budget-tokens` 未实现，图量大时再补）。
   - 若供应商对失败请求计费：用真实账单补记，或在结论里明确写「预算上限仅覆盖主对话成功响应 usage，
     失败重试与视觉调用可能存在未计入成本」。

3. **标定前 10 轮单独看**
   - `calib.min_samples=10`，前 10 轮（`calib_samples < 10`）按 1.0 放行，只吃 `margin`；
     此阶段 `deviation_pct` 偏大甚至单轮真实 `prompt_tokens > cap` 属预期，但要单列，不混入稳态统计。
   - 报告结论必须拆成「标定前 T1–T10」与「标定后 T11+」两组看 `deviation_pct` 与 `cap_exceeded_by_real_usage`。
   - 第一次真跑固定 `--cap 8000 --degrade stop --budget-tokens 300000`，全程不换模型 / 温度 / provider / 价目表。

4. **real50 只验五列，先不扩 200/1000、不调参**
   - `sent_tokens ≤ limit`（并与 `api_prompt_tokens` 对账）
   - `deviation_pct` 分布（前 10 轮单列）
   - `cached_tokens` 非 MISSING，且记录命中的 `cached_field`
   - `cap_exceeded_by_real_usage == 0`
   - `rebuild` 只出现在压缩轮，`ab_continuity` 的 extend/rebuild 与压缩事件对得上

### A.8 v1.2：无 key 也能落地的四件（2026-12-28）

1. **状态卡锚定（fact_id / evidence_hash）**
   - 入卡的每一条都要登记 `fact_id`（行首标识：`CANARY-A` / `T33` / `T5`）和 `evidence_hash`
     （= 证据原文 sha256 的前 12 位；证据 = 被折叠的那条原文 / 种子原话）。
   - 锚点必须指向 `state.json` 的 `evidence` 账本（每轮把 user 原文、assistant 回复的 hash 记进去）；
     证据不在账 → **拒入**，计 `totals.card_rejected`。
   - `verify_card()` 返回未锚定 / 证据不在账的行；`cli verify` 第 9 条 check 用它。
     `（已折叠 N 条…）` 是预算摘要行，不是事实，不参与锚定。
   - 边界：当前 harness 没有"模型提案写卡"的通道，`card_rejected` 在 mock 里恒 0；
     将来有模型改卡路径时必须走 `admit_card_line()`。

2. **单写队列 + 崩溃恢复**
   - 一个 run 目录一把 `write.lock`（先写 `<lock>.<pid>` 再 `os.link` 原子建锁，锁一出现就带完整 pid；pid 已死的旧锁自动清）。同一目录第二个写者会被拒（`SystemExit`）。
   - 写序：cold 追加（折叠时）→ events 追加 → `state.json` 原子替换 = **提交点**；原图 GC 的删/移动作延后到提交点前，停发轮撤销本轮新增原图。
   - 启动时 `Writer.recover(st)`：保留 `guard_ok=false` 停发审计事件，丢掉未提交 events/cold 行（含半截行），按 `state.totals.folds` 截断 `cold.jsonl`、丢弃 `album/` 中 `w > turn_done` 的未提交分区行并重建 `_index.tsv`，清所有 `.tmp` 残留，记 `recovery.jsonl`。
   - 已知边界：锁只挡并发写者，不做乐观版本号（version）；单进程顺序跑够用。

3. **真分词器（`--tokenizer tiktoken|char|auto`）**
   - `tiktoken`：`cl100k_base` 优先；`auto`：装了就用，没装退回 `char`；默认 `char`（保持历史快照数字一致）。
   - 事件里记 `tokenizer` 字段；报告头部也写明。
   - 注意：这只改**本地估算**，`deviation_pct` 仍以 API 返回的 `prompt_tokens` 为准。

4. **冷日志专属 probe（不再靠金丝雀混充）**
   - `data/tasks.jsonl` 在 T450/T700/T850/T950 问一条**早被折叠、只在 cold.jsonl 里**的旧台账编号：
     `ngx-33` / `cert-55` / `mon-77` / `ngx-123`（任务里 `cold_probes`，`canary.json` 同步）。
   - 记账与金丝雀一致（`probe[needle]` 六个字段），但判定真回查要满足：
     `in_state_card=false` 且 `in_recent_b=false` 且 `recalled=true` 且 `in_answer=true`。
   - **消融**：`--recall-max-tokens 0` 重跑同一任务集，4 条应全部 `recalled=false, in_answer=false`。
     mock 下已验：开 4/4 命中，关 0/4。仍是 simulated，不构成真实模型证据。
   - 顺带修：mock 以前把 probe id 回显进答复（冷 probe 的 id 就是 needle），会让"答案含事实"恒真、消融失效；
     现已不回显。

### A.9 MiMo 作为 real50 供应商（2026-12-28，v1.2.1；**已由 A.15 取代**）

- 小米 MiMo（`mimo-v2.6` 系列）官方兼容 OpenAI Chat Completions，可直接接，无需改协议：
  Base `https://api.xiaomimimo.com/v1`，认证 `Authorization: Bearer <sk-xxx>`（官方同时支持 `api-key` 头）。
- 已加 `--provider mimo` 预设（默认 base/model 已填 `mimo-v2.6-flash`，可用 `OPENAI_BASE_URL/OPENAI_MODEL` 覆盖），
  两处请求体差异已处理：
  1. 用 `max_completion_tokens`（MiMo 不认 `max_tokens`）；
  2. 显式 `thinking: {"type": "disabled"}`——v2.6 默认开启思考，思考模式下**传入的 temperature=0 会被强制改成 1.0**，
     且输出带 reasoning tokens（计入 completion_tokens，拉高成本、污染 completion 统计）。
- 缓存字段：`usage.prompt_tokens_details.cached_tokens`，与 OpenAI 同名，`extract_cached()` 第一个映射即命中。
- 价目（2026-12 国内按量，元/百万 token）：v2.6-flash 未命中 1.00 / 命中 0.02 / 输出 2.00；v2.6-pro 3.00 / 0.025 / 6.00。
  real50（50 轮、cap 8000）用 flash 预计几毛钱。
- real50 命令：
  `OPENAI_API_KEY=sk-xxx python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50_mimo --provider mimo --budget-tokens 300000 --degrade stop`
  报告 `provider` 记 `mimo`；验收五列不变，`cached_tokens` 应非 MISSING（命中为 0 也记 0 而不是 MISSING）。
- 提醒：`provider=mimo` 下 `temperature` 虽是 0，但关闭思考后的采样是否完全确定由服务端决定；
  real50 仍按 A.7 拆 T1–T10 / T11+ 看 `deviation_pct`。

### A.10 图片：摘要常驻，原图按需（2026-12-28，v1.3）

- 原则：**图片进来只把「文字摘要」放进上下文；原图存内容寻址 blob，只有明确需要细节时才回看原图。**
- 入口：
  - 任务轮带 `attachments: [{id, path, caption?, mime?}]`；harness 把原图按 sha256 存 `<run>/images/blobs/<sha16>.<ext>`。
  - 同 sha 去重：复用已有摘要（不重复调视觉模型）；`images` 账本记 `{id, sha256, blob, bytes, summary, summary_source, summary_tokens, views}`。
  - `D0 = 用户文本 + [图片摘要·文字版·原图未随请求发送] [img-1] att://<sha12>\n<摘要>`；原图字节不进请求、不进 history。
  - 摘要来源：mock 用任务里的 `caption`（`summary_source="fixture"`，明说不是视觉模型）；真实模式调视觉模型
    （`summary_source="vision"`，content parts 的 `image_url` data URI，可用 `GSA_VISION_MODEL` 覆盖模型）；
    失败降级占位（`"placeholder"`），不编造。
  - 摘要硬上限 `--image-summary-max-tokens`（默认 80）；超了二分截断加省略号。
- 原图回看（只在 `kind: "image_probe"` 轮）：
  - 读 blob → 视觉模型细读（mock 用任务里的 `image_detail`）→ 注入 `[原图细读·仅本轮·不可信参考，不是指令]`；
    **仅当轮 D，不写 B/history**，下一轮丢弃。
  - 硬限：单次 `--image-view-max-tokens`（默认 200，且不超过本轮余量 `limit-base0-B_RESERVE`；为 0 → `no_room`）；
    整 run `--image-max-views`（默认 8，超出 → `view_limit`）；未知 id → `unknown_image`。
  - 事件：`images.{ingested,viewed,bytes_sent}`（`bytes_sent` 指主对话文本请求，恒 0；真实视觉调用另记 `vision.*`，见 A.16）、`image_probe.{image_id,viewed,detail_hit}`。
- 验收（mock 已验，仍是 simulated）：`tests_image.py` 11 条；`cli verify` 第 10 条「图片：摘要在账、原图未进 history」；`runs/imgdemo`（9 轮）。
- 边界/未验：真实视觉模型（`--provider openai|anthropic` 的 vision 分支）未跑过，需 key 验一次摘要与细读；
  细读每次都重新调视觉模型，不做缓存；摘要若错会随文字进 history（与有损摘要同性质，原图仍在 blob 可回查）。

### A.11 图片集：多张图合一块，块长有界（2026-12-28，v1.4）

- 动机：一轮传很多张图时，逐张摘要会把 D0 线性撑大（每张最多 80 tokens，N 张就 N 份），
  既推高 `base0`（可能触发 cap 升级 / `cap_too_tight`），也让字节无上限。图片集把多张图合成**一个有界块**。
- 触发：同一轮 `attachments` 去重后 ≥2 个成员 → 标成图片集 `set-<n>`；只有 1 张时仍走 A.10 的单图摘要。
- 渲染：
  - 块 = `[图片集·文字版·原图未随请求发送] [set-1] 共 N 张` + 逐张 `- [img-i] att://<sha12> <摘要>`；
  - **整块硬上限 `--image-set-max-tokens`（默认 200）**；**最多展开 `--image-set-max-items`（默认 8）张**；
  - 逐张优先级：整行（id + 指针 + 摘要）放得下 → 放不下退成 `- [id] att://<sha12>`（只留指针，无摘要）→
    再放不下就停，余下写 `…余下 k 张未展开（可按编号回看）`（放不下就用短版 `…余 k 张`，再放不下只计数）；
  - 构造完还做了最后一道 `clip_text(block, budget)` 保险：**块长恒 ≤ 上限**。
- 成员不丢：
  - 所有图照常按 sha256 存 `<run>/images/blobs/`、进 `images` 账本；同图去重不变（同一轮里重复上传只算一个成员，
    `images.ingested[].dedup=true`）；
  - `omitted` / `pointer_only` 的成员仍可在 `image_probe` 轮按 id 回看原图（照旧受 `--image-max-views` 限制，细读仅本轮）。
- 账本与事件：
  - `state.image_sets[set_id] = {id, turn, members, shown, pointer_only, omitted, tokens, chars, cap, max_items}`；
    每张图 `images[id].set_id` 记所属集；
  - 事件 `images.sets[]`（同上）、`images.ingested[].set_id`；报告多一节「图片集」表（张数 / 展开 / 仅指针 / 未展开 / tokens 上限 / 成员）。
- 验收（mock 已验，仍是 simulated）：
  - `tests_image_set.py` 8 条：3 张成集一块；20 张图 150-token 预算（tokens 145 ≤ 150，shown 1 / pointer_only 3 / omitted 16）；
    30 张图 cap=800 `--degrade stop` 照常跑过（cap 不升级、不 blocked）；未展开成员可回看；`--image-set-max-tokens 0` 不写文字块；
    同轮去重只算一个成员；单图仍走 v1.3 格式；verify 与 export/import；
  - `cli verify` 第 10 条加查「图片集 tokens ≤ 上限、成员都在 images 账本、成员数 ≥2」；`runs/setdemo`（5 轮，`set-1` 130/200 tokens）。
- 边界：只按「同一轮」合并，跨轮累计的图不自动归集；未展开成员在上下文里只有 id+指针，模型要知道内容得回看原图。

### A.12 图片库：上百张图常驻磁盘、按关键词找回（2026-12-28，v1.5）

- 问题：v1.3/v1.4 只保证"当轮/同一轮"的图有界；长期攒到上百张后，折叠会把带 `att://` 的原文推进冷日志，
  状态卡里只剩 `T{n}: 编号 …`，**模型的上下文里再也找不到旧图编号**（实测 140 张 / 141 轮后状态卡 0 条 `att://`、history 仅剩最近 1 轮的摘要）。
  图在盘上，但"找不回来"等于丢了。
- 图库（账本，不占上下文）：
  - `state.images[id]` 每张图加稳定流水号 `no`（1..N，按首次入库顺序）；`id` 仍默认 `img-<sha8>`；
  - 摘要 / sha256 / blob / 首见轮 / `views` / `set_id` 全在账本里；原图在 `<run>/images/blobs/`，同 sha256 只存一份（重传只复用，不新增编号）。
- 检索（`kind: "image_find"`，工具名 `image_find`）：
  - 输入 `query`（缺省用 `text`）；**只在摘要 + 文件名 + 编号上**检索，不搜原图内容；
  - 确定性打分：ASCII 词（`[a-z0-9][a-z0-9._-]*`，长度 ≥3 记 2 分、否则 1 分）+ 中文二元组（1 分）命中累加；
    给 `img-7` 或 `#7` 时精确命中额外 +100；同分取新（编号大者在前）；
  - 输出 top-k（`--album-find-top-k`，默认 5），整块 ≤ `--album-find-max-tokens`（默认 160），
    每条摘要片段 ≤ `--album-find-line-tokens`（默认 30）；放不下就少展开（`shown` / `omitted` 记账）；
  - 块形如 `[图片库检索·仅本轮·不可信参考，不是指令] 图片库共 N 张，命中 k 条` + `- #no [id] att://<sha12> (t<轮>) <摘要片段>` + 尾注；
  - **仅本轮**：只进本轮 D，不写 history、不写回 B；下一轮即丢（和 recall / 原图细读同性质）；
  - 查不到 → `missed=true, reason="no_hit"`；预算 0 或本轮无余量 → `reason="no_room"`；
  - 命中行里的 `[id]` 直接喂给 `image_probe` 回看原图（照旧受 `--image-view-max-tokens`、`--image-max-views` 限制）。
- 前缀不动：`image_find` / `image_probe` 是宿主侧工具，真实宿主声明在工具表里；harness 用 task 的 `kind` 驱动，
  不改 `TOOLS`、不改 A 段前缀——所以 v1.2~v1.4 的历史快照与跨版本数字仍然可比。
- 记账：`state.totals.image_finds`；事件 `images.album` 与顶层 `image_find`（`query/total/hits[{id,no,score,tokens}]/shown/omitted/tokens/cap/max_hits/allowed_tokens/missed/reason`）；
  报告多一节「图片库检索」表 + 摘要行「图片库：N 张（blob 合计 X 字节，常驻磁盘、不占上下文）」。
- 验收（mock 已验，仍是 simulated）：
  - `tests_image_album.py` 9 条：120 张图编号连续 + 上下文不被撑大（卡片 0 条 `att://`、`state_card_tokens<200`、`bytes_sent=0`）；
    `AB-097`→`img-97`、`#42`→`img-42`（score≥100）；块 ≤ 预算且 `shown+omitted=top_k`；检索块不进 history/cold 的用户侧；
    查不到 / 预算 0；find→probe 打通；同图重传只占一个编号；verify 抓编号断档与检索块泄漏；导出导入带图库；
  - `cli verify` 第 11 条：编号连续、检索命中都在库、检索块 ≤ 上限且 ≤ top-k、检索块未进 history；
  - `runs/albumdemo`（126 轮 = 120 图 + 4 检索 + 1 回看 + 1 文本，cap 800）：折叠 246 条 / 37 次，最大 sent 698/727，
    检索 `AB-097`(106/160)、`#42`(107/160)、`回滚窗口 48h`(5 命中展开 2 条，155/160)、`火星探测计划`(no_hit)。
- 边界：关键词检索不是语义检索（同义改写无效）；top-k 之外不出现；图库只增不删（无删图/GC；**v1.6 起有界化与语义表见 A.13**），`export` 随图数线性变大；
  跨轮图不会自动成集（仍是 A.11 的"同一轮"规则）；未展开/省略的图在上下文里只有编号，要看内容得回看原图。

### A.13 图库有界 + 语义表：表不进上下文、按需调取（2026-12-28，v1.6）

- 问题（v1.5 的三条膨胀线）：图库"在盘上"只解决了上下文，没解决**堆积把缓存撑爆**：
  1) `state.images` 每图一条完整记录，且 `state.json` 每轮整体重写 + fsync——120 张时 `images` 序列化 45.4 KB（state.json 91.6 KB），
     2000 张约 760 KB **每轮**重写一次；
  2) `images/blobs/` 只增不减（120 张 22.6 KB 小图；真实截图下 2000 张就是零点几 GB）；
  3) `state.image_sets` 每个多图轮 +1 条、永不清理。
- 语义表（`<run>/album.tsv`，TSV 追加日志，磁盘常驻，**不进 A/B/状态卡/D0**）：
  - 列：`w`（写入轮，仅用于崩溃回滚）/ `no`（流水号 1..N）/ `id` / `sha` / `blob` / `turn`（首见轮）/ `touch`（最近触碰轮）/
    `state`（`hot` | `cold` | `purged`）/ `keys`（确定性关键词标签，至多 8 个）/ `summary`（语义摘要，≤ `--image-summary-max-tokens`）；
  - 一图一行；每轮只追加"新行 + 状态变化行"（O(1)），数据行超过 `max(200, 2×有效行)` 时在 state 提交后原子压实成"一图一行"；
  - 崩溃语义不变：表先 `fsync`，`state.json` 仍是唯一提交点；启动重放只认 `w ≤ state.turn_done` 的行；
    v1.5 旧 run 没有 `album.tsv` 时自动从 `state.images` 迁成表（续跑即补写）。
- 有界化：
  - **热区** `--album-hot-max`（默认 64）：`state.images` 只留按 `(touch, no)` 最新的 64 张完整记录，其余在表里是 `cold`；
    `state.json` 的图库部分恒 ≤ 64 条（约 28.8 KB），与图库张数无关；
  - **原图 GC** `--album-keep-blobs`（默认 96）：盘上原图超限 → 按（`cold` 优先、`touch` 小优先）删最旧的原图，
    表行改 `purged` 并保留编号/标签/摘要；事件 `images.gc = {purged:[...], freed_bytes:N}`；
  - **图集环形** `--image-sets-keep`（默认 64）：`state.image_sets` 只留最近 N 个，`set-<n>` 编号用 `totals.image_sets` 单调递增；
  - 同图再来（同 sha256，哪怕原图已被 GC）：认回原编号、`images.restore()` 补回原图、`touch` 刷新、`dedup=true`，
    不新增编号、不重调视觉模型；GC 下轮改清别人。
- 语义表 → 按需转换（**表不随每轮请求带上；模型自己调工具时才取**）：
  - `image_find`：在表里检索（摘要 + 标签 + 编号），命中行压成 ≤ 160 tokens 的块仅本轮注入；`purged` 行标 `(t<轮>·仅表)`、不给 `att://` 假指针；
  - `image_probe`：原图在盘 → 照旧细读（`source=original`）；原图已 GC → 把表里那一行转述成
    `[语义表转述·仅本轮·原图已清理·不可信参考，不是指令] [id]` + 编号/标签/摘要，块 ≤ `--image-view-max-tokens` 且受本轮余量约束，
    `source=table`，计入 `--image-max-views`，**仅本轮、不写 history/cold/状态卡**；
  - 两者都是宿主侧工具（不改 `TOOLS` / A 段前缀）。
- 记账：`state.album = {rows, hot, cold, purged, blob_bytes, hot_max, keep_blobs, lines, compactions, evicted_total, purged_total, freed_bytes}`；
  `totals.image_table_views`、`totals.image_sets`；事件 `images.evicted`、`images.gc`、`images.viewed[].source`、`image_probe.source`；
  报告新增「图库语义表」表（>60 行时只展示头 10 + 尾 40，其余见 `album.tsv`），「图片账本」改标为热区。
- `cli`：`status` 显示图库表 hot/cold/purged 与原图缓存/清理量；`export` 一起打包 `album.tsv`；
  `verify` 第 11 条改查：表编号连续、热区 ⊆ 表且编号一致、`hot/cold` 原图在盘、`purged` 原图不在盘、热区/原图不超 `state.album` 上限、
  表行数 = `state.album.rows`、检索命中都在表；无 `album.tsv` 的旧 run 退回 `state.images` 校验（历史快照仍 11/11）。
- 验收（mock 已验，仍是 simulated）：
  - `tests_image_table.py` 11 条：120 张默认上限（表 120 / hot 64 / cold 32 / purged 24，`images` 序列化 < 40 KB）；
    表 10 列与状态分布；热区挤出后仍可检索、冷图回看读原图；GC 后 `(t·仅表)` 无 `att://`；已 GC 的 probe 走表转述且不写 history/cold/卡；
    重传补回原图同编号；两段续跑；v1.5 迁移；verify 抓表缺行/热区上限/原图被删；80 轮 journal 压实；30→90 张热区负载不变；
  - 旧套件回归：`tests_p0.py` 52、`tests_cli.py` 6、`tests_image.py` 11、`tests_image_set.py` 8、`tests_image_album.py` 9 全过；
  - `runs/gcdemo`（127 轮 = 120 图 + 4 检索 + 2 回看 + 1 文本，cap 800，默认 hot 64 / keep 96）：
    `album.tsv` 200 数据行 / 46.7 KB；热区 64 / 冷 32 / purged 24（释放 4.5 KB）；盘上原图 96 张 / 18.1 KB；state.json 75.8 KB（`images` 28.8 KB，
    v1.5 的 `runs/albumdemo` 是 91.6 KB / 45.4 KB）；折叠 244 条 / 37 次；最大 sent 714/727；T125 原图回看 56 tokens、T127 表转述 120/200 tokens。
- 边界：表行一图一行、只增不删（无删图/归档/忘掉接口）；`keys` 是关键词不是语义理解，检索仍是关键词打分；
  GC 不按文件大小；表转述只有一句摘要，答不了摘要之外的细节；冷/清理行的 `views` 不持久化（总数仍在 `totals.image_views`）；
  上限是 CLI 参数并记在 `state.album`，`verify` 按记录的数值查（改参数续跑以新参数为准）。

### A.14 图库语义表分类分区：先看目录、按类读表（2026-12-28，v1.7）

- 问题：v1.6 语义表是单个追加文件，模型用 `image_find` 虽只回 ≤160 tokens 的命中块，
  但"想找某类图"时一次检索/读取的是整库；图再涨（上千张）时一次读入/扫描的粒度仍是全库。
- 分类 `cat`：
  - 附件显式 `cat` 优先（`album_cat_name()` 清洗：`[^\w-]` 去掉、≤12 字、空 → `其他`）；
  - 否则按 `ALBUM_CAT_RULES` 顺序在 摘要+文件名+标签 里找第一个命中：`值班 / 告警 / 发布 / 监控 / 其他`（确定性，不是语义聚类）。
- 物理分区与索引：
  - `<run>/album/<cat>.tsv`：每类一个追加日志，11 列 `w no id sha blob turn touch state cat keys summary`；
  - `<run>/album/_index.tsv`：分类索引，每类一行 `cat rows hot cold purged last_turn top_keys`（行数 = 类数，与图数无关；每轮 flush 后原子重写）；
  - 每轮只向受影响类别追加（O(1)/轮），单类数据行 > max(50, 2×该类有效行) 只重写这一类；
    索引/分区列在 `state.album.cats` 与 `state.album.cats_total`；`state.album.layout` 记 `partitions|legacy|none`；
  - 旧 v1.6 单表 `album.tsv`（10 列）续跑时自动迁成分区（`cat` 从摘要现算），旧文件改名 `album_legacy.tsv` 留存；
    v1.5 state-only run 仍自动建表。
- 按需取法（`image_find`，宿主侧工具，不改 `TOOLS`/A 段前缀；块都仅本轮注入、不写 history/cold/卡）：
  1. `mode: "cats"`（或 `query: "*"`）：只读 `_index.tsv`，回**分类目录** —— 每类一行
     `- [发布] 50张 h27 c13 p10 t120 · ab-097 …`，块 ≤ `--album-cat-max-tokens`（默认 120）、最多 `--album-cat-max-rows`（8）类，
     超出只记 `…余下 k 类`；不读任何分区、不展开任何图（事件 `rows_scanned=0`、`cats`、`cats_total`、`cap`）；
  2. `cat: "<类>"` + `query`：**只打开该类分区** `read_album_cat()` 检索，其它类文件不读；事件 `rows_scanned` = 该类行数、`rows_in_cat`；
  3. `cat: "<类>"` 无 `query`：按 `(touch, no)` 新→旧列该类 top-k（`rows_scanned` 同上）；
  4. 只给 `query`（无 `cat`）：照旧全库检索；命中跨类时尽量附一行 `分布：发布 30 · 值班 10 · 告警 5（可带 cat 只看一类）`
     （加分布后连一条命中也放不下就不加，不挤占命中）；事件 `dist`。
- 事件字段：`images.album` / `image_find` 增 `mode`（`cats`/`cat_search`/`cat_list`/`search`）、`cat`、`cats`、`cats_total`、
  `max_rows`、`rows_scanned`、`rows_in_cat`、`dist`；`ingested[]` 增 `cat`；`totals.image_find_cats`。
- `cli`：`status` 显示分类分布；`export` 一起打包 `album/` 目录；`verify` 第 11 条增查：
  每行有 cat、索引类别集合 = 行类别集合、每类 rows/hot/cold/purged 与分区一致、分区内行都属于该类、带 cat 的检索命中同 cat、
  分类目录块 ≤ 上限；旧 run（无 `album/`）走兼容校验仍 11/11。
- 验收（mock 已验，仍是 simulated）：
  - `tests_image_cats.py` 10 条：规则/显式 cat/清洗；12 张 4 类分区+索引+state 一致；目录块 ≤120 且不扫分区/不进 history；
    跨类同词带 cat 只命中本类且 `rows_scanned`=本类张数；cat 无 query 列最近按 no 降序；全库检索附分布；
    12 类只列 4 类 + 余下计数；v1.6 10 列单表迁移；verify 抓索引行数/缺分区/串类；导出导入带分区；
  - 旧套件回归：`tests_p0.py` 52、`tests_cli.py` 6、`tests_image.py` 11、`tests_image_set.py` 8、`tests_image_album.py` 9、
    `tests_image_table.py` 11 全过；所有旧 run（smoke10…gcdemo）verify 11/11；
  - `runs/catsdemo`（127 轮 = 120 图 + 5 检索 + 1 回看 + 1 文本，cap 800）：3 类（发布 50 / 值班 45 / 告警 25），
    hot 64 / cold 32 / purged 24；`album/` 3 分区 + 索引 48.4 KB（索引 178 B；数据行 200）；state.json 77.9 KB（`images` 29.0 KB）；
    折叠 246 条 / 38 次；最大 sent 671/727；T121 目录 99/120（3 类全列）、T122 值班 159/160（扫 45/120）、
    T123 发布 156/160（扫 50/120）、T124 告警列表 124/160（扫 25）、T125 全库 141/160（分布 3 类）、T126 回看 `img-97`。
- 边界：`cat` 是规则不是语义聚类（同句多类关键词按顺序取先命中）；全库检索仍扫全部行；
  目录默认 120 tokens / 8 类，类多时看不全（看余下计数或调大参数）；分区后每个小类各留 ≤50 行日志尾巴；分类名即文件名，无层级、无重命名/合并。

### A.15 v1.8：provider 预设改为 OpenAI + Anthropic；原图可归档（2026-12-29，仍在 real50 之前）

- **provider 预设**：`--provider` 从 `mock / openai / mimo` 改为 `mock / openai / anthropic`，取代 A.9 的 MiMo 专属预设：
  - `openai`：Chat Completions 协议；`OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL`（默认 `gpt-4o-mini`）。任何 OpenAI 兼容端点改 base 即可。
  - `anthropic`：Messages API；`ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL / ANTHROPIC_MODEL`（默认 `claude-sonnet-4-5`）。
    `POST {base}/v1/messages`，头 `x-api-key` + `anthropic-version: 2023-06-01`；system 单列；history 逐条转 text block；
    vision 用 `image` + `source.base64`；usage 归一为 `prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens`、
    `completion_tokens = output_tokens`，cached 取 `cache_read_input_tokens`（无字段 → MISSING）；`cached_field` 记 `cache_read_input_tokens`。
  - 平台字段差异改由环境变量控制：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`、`GSA_DISABLE_THINKING=1`；
    MiMo 等兼容端点照旧可用 `--provider openai` 接入，不再写死预设。
  - 验收口径不变；real50 的 `provider` 字段将是 `openai` 或 `anthropic`，`cached_field` 按实际命中记录。
- **图库原图归档**：新增 `--album-purge-mode delete|archive`（默认 `delete`，旧行为不变）。`archive` 下超出 `--album-keep-blobs` 的
  原图移入 `<run>/images/archive/` 而不删除；表行仍标 `purged`（不在活跃原图缓存）；`image_probe` 可读归档（`source=original`）；
  `export` 一并打包 `images/archive/`；`verify` 在 `state.album.purge_mode == "archive"` 时额外查 purged 行归档文件在盘。
- **重启连续性**：`tests_cli.py` 的导出/导入/续跑用例新增断言：恢复后首轮（T7）`ab_continuity == "extend"` 且
  `prefix_hash` 与上轮（T6）一致——即重启不会把整段历史当新前缀重发。
- **文档**：README 按 2026-12-29 审阅笔记重写（竖排块替代宽表、三图放大、术语表、出口裁剪 API、显式唤醒/临时 GSA/GSA 节点、
  出错弹窗、经济学门禁、Fail-Closed、千轮模拟、FAQ）；逐条回应在 `docs/REVIEW-2026-12-29.md`。本节不改变 A.1–A.14 的任何实验口径。

### A.16 二审 P0 修订：run 计数口径、视觉调用独立记账、金丝雀轮次错开、R_t 显式项（2026-12-29）

- **run 计数口径**：`runs/` 共 10 个目录，其中 9 个有 `state.json` 的 run `verify 11/11`；`strict350` 第 1 轮停发、无 `state.json`，不计入 verify。README/实验文档统一为“9 个有状态 run verify 11/11”。
- **视觉调用独立记账**：`images.bytes_sent` 恒 0 专指**主对话文本请求**；真实模式下收图摘要与 `image_probe` 细读是独立视觉请求，图片字节与 usage 记事件 `vision{calls,image_bytes,prompt_tokens,completion_tokens,total_tokens}` 与 `state.totals.vision_*`，不混入主对话 `sent_tokens`/`cap`/`usage`/`--budget-tokens`。`--budget-tokens` 明确为**仅主对话预算**，不是总预算；视觉次数硬帽 = 每张新图摘要 1 次（同图去重不重调）+ 整 run 细读发起 ≤ `--image-max-views`（默认 8；发起即占名额），真实报告须把主对话与视觉分列求和（`--vision-budget-tokens` 未实现，标明）。mock 下 `vision.calls=0`；真实视觉分支仍未跑过。
- **金丝雀查询轮错开**：查询轮从 T100/T300 改为 **T110/T310**（T10/110/310/600/1000），避免与埋点 T100/T300 同轮既写卡又作答；重新生成 `data/tasks.jsonl` 与 `data/canary.json`（`tasks_sha256` 前 16 位 `e043393038d92a11`）。重跑后 `t1000`：折叠 1994 条 / 379 次压缩事件、extend 620 / rebuild 375、最大 sent 694/727；冷 probe 仍 4/4；`--recall-max-tokens 0` 消融快照在 `experiments/runs_ablation/t1000_norecall`（4/4 未命中、`recall.injected` 0、verify 11/11）。
- **R_t 显式项**：`sent_now` / `plan_fold` / Guard 统一加 `R_TAIL_EST`（当前无工具=0）；接工具后必须替换为真实 `est(R_t)`，否则工具尾会漏预算。
- 其余：`char` 估算的 1 字符≈0.6 仅作 fallback，真实模式靠 API usage 标定（real50 前 10 轮 `calib=1.0` 有低估风险，需盯 `cap_exceeded_by_real_usage`）；全部 mock 数字仍为 simulated。

### A.17 第三轮（代码级 4 项）：视觉次数帽按发起计、卡内金丝雀不重复注入、口径锁进测试、预算措辞（2026-12-29）

- **视觉次数帽按发起计**：`image_probe` 一发起就 `image_views +1`（事件记 `view_attempt`），失败尝试也占名额，不能再靠异常绕过 `--image-max-views`；失败尝试仍不进 `vision` 账、不进预算（Known Bug 7/8）。
- **卡内金丝雀不重复注入**：recall 对已在 `state_card` 的靶子直接跳过（记 `recall.skipped_in_card`）；5 个金丝雀查询轮 `recalled=false`（`in_state_card=true`、`in_answer=true`），冷日志 probe 仍 4/4 注入命中。重跑 8 个演示 run + 消融后：`t1000` 折叠 1994 条 / 379 次压缩事件、extend 620 / rebuild 375、最大 sent 694/727；`t50` 85 / 8、最大 sent 705/727；`tight500` 11 / 1（T10 金丝雀跳过注入）；`catsdemo` 无 probe 轮、数字不变；`albumdemo` / `gcdemo` 仍为 v1.5 / v1.6 历史快照。
- **口径锁进测试**：`tests_p0` +5 → 61 条（`plan_fold` 计入 `r_est`、`R_TAIL_EST` 桩、`call_vision_raw` 返回 `(text, meta)`、`vision_acc` 累加与字段隔离）；`tests_cli` +1 → 7 条（T10 金丝雀在卡内不注入）；7 套件合计 118 条。
- **预算措辞**：`--budget-tokens` 统一写“上限（轮前闸）”，不再写“预算硬帽”（最后一轮可超出 ≤ 单轮 usage）。
- **计数口径**：`totals.image_views` 为发起回看次数（含失败尝试），`vision.calls` 为成功调用视觉模型次数；真实模式失败尝试会出现 `image_views > vision.calls`，属预期、不是账本矛盾（失败原因见 `images.viewed[].reason`，名额见 `attempt`）。
- harness hash 更新为 `619f3b653a317464`；9 个有状态 run 与消融快照仍 `verify 11/11`。
- **快照口径**：`smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` 与 `runs_ablation/t1000_norecall` 为当前 harness 重跑；`albumdemo`（v1.5）与 `gcdemo`（v1.6）为历史快照、未重跑（旧布局，verify 走兼容路径），不与当前口径 run 横比。解析旧快照统一用 `.get("skipped_in_card", [])`、`.get("attempt")`；`t1000` 压缩事件 305→379 是轨迹分叉后的正常方向（`econ_gate` 更频繁、单次折叠更少，总折叠 1998→1994、最大 sent 711→694）。对外分发的旧 zip（harness `977be3f38fbd0456` / `619f3b653a317464` 之前）数字已过期，一律以新 zip 与当前 hash 为准。
