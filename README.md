# general-super-agent

> **让一个对话聊一辈子：不换窗、不丢连续感、API 出口永远有界、不炸缓存。**

面向本地 Agent 的**跨宿主会话外壳 + 出口治理层**。

对外，用户只面对一个持续会话；对内，每次发往 LLM API 的请求都经过硬裁剪、预算预留与可审计探针；记忆外置、冷热分层、按需回查，状态与日志可导出、可备份、可迁移。

**主体结构**：**会话外壳 + 可迁移状态 + 可对账出口 + 最小 Guard**；压缩器可插拔——宿主默认、外部实现或 GSA 自带压缩均可接入。相邻实现与共存边界见 [docs/RELATED_WORK.md](docs/RELATED_WORK.md)。

![Status](https://img.shields.io/badge/status-design%20manifesto-orange)
![Stage](https://img.shields.io/badge/stage-pre--mvp-lightgrey)
![Claims](https://img.shields.io/badge/claims-none%20until%20verified-red)
![Scope](https://img.shields.io/badge/scope-local%20control%20plane-blue)

> **Status: Design Manifesto / WIP Placeholder.**
> 本仓库当前处于架构收敛与 MVP 前阶段，尚无可运行成品，也不声明任何性能、省钱、缓存命中或记忆准确率数字。
> 未来所有指标必须来自真实 API `usage`、原始日志与可复现脚本；不编数据、不滑窗挑样本、不混模型口径、不手改日志。

**这份 README 怎么看**

| 想了解 | 看哪里 |
|---|---|
| 整体思路、边界、现在做到哪 | 本文件 §1–§8 |
| 出口布局、不变量、记忆分层、Fail-Closed 的正式口径 | [docs/V1_CONTRACT.md](docs/V1_CONTRACT.md) |
| 千轮实验怎么验、每个版本改了什么（附录 A.1–A.14） | [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.md) |
| 可运行的 harness、单测、演示 run、参数 | [experiments/](experiments/) |
| 图片这条线（摘要 / 图片集 / 图库 / 分类分区） | 本文件「你的图片去了哪里？」一节 + 协议 A.10–A.14 |

---

## 1. 为什么需要它

长对话 Agent 最终都会撞上四堵墙：

1. **上下文线性膨胀**：每轮都重发历史，第 N 轮的请求带 N−1 轮的内容，累计消耗是 O(N²)。窗口再大也只是把撞墙时间往后推，不改变这条曲线。
2. **前缀缓存被动态内容击穿**：缓存要求前缀逐字节相同。只要 System Prompt 里混进时间戳、轮次、心情或当前状态，或者把状态卡塞进 system，每轮前缀都变，Prefix/KV Cache 整段作废，后端按全价重算。
3. **记忆不是变脏就是变丢**：摘要一压，关键路径 / ID / 返回码最先丢；为了找回又做检索，检索结果一轮轮滚进上下文，变成新的垃圾；更糟的是模型会自信地编出不存在的路径和编号。
4. **为了不炸只能不停开新窗**：用户被迫复制交接摘要、手动开新会话，“同一个它”消失，关系与项目连续性断掉。

`general-super-agent` 不追求“模型无限吞字数”，而是做一层会话外壳与出口治理层。四堵墙各对应一条可检查的规则：

| 墙 | GSA 的做法 | 落点（可查） |
|---|---|---|
| 上下文膨胀 | 每轮发送前裁剪：稳定前缀 + 已提交历史 + 当前输入 + 状态卡；旧原文留本地冷日志，不重发 | 出站硬上限 `sent_tokens ≤ limit`，逐轮记入 `events.jsonl`，`cli verify` 校验 |
| 缓存被击穿 | A 段（System + 工具表）字节冻结；状态卡、检索片段等易变内容一律放在最后一轮 user 消息的 D 之后 | `ab_continuity`（`first / same / extend / rebuild`）逐轮记账；`rebuild` 只允许在压缩轮 |
| 记忆变脏 / 变丢 | 状态卡只收有证据的事实（`fact_id` + `evidence_hash`，证据不在账就拒入）；冷日志按指针回查，片段仅本轮、带 untrusted 标记 | `verify_card()`、`card_rejected`、`cold.jsonl`、`--recall-max-tokens` |
| 被迫换窗 | 对外一个 `conversation_id`；检查点 / 压缩 / 冷热切换都发生在内部，用户不感知 | 1000 轮 harness 全程同一 `conversation_id`，不换 run、不手动交接 |

> 对外，一个会话聊到底；
> 对内，每次请求有边界；
> 记忆外置、按需回查；
> 缓存、状态、失败路径全部可审计。

---

## 2. 为什么叫 General

不是“什么都能干”的 General，而是**通用外壳**：把会话外壳、预算、审计和恢复与具体宿主、模型、应用解耦。每个“解耦”都对应一条明确的接口边界，以及一条它**不承诺**的边界：

| 解耦维度 | 具体做法 | 边界（不承诺什么） |
|---|---|---|
| 跨宿主 | 契约只定义“出口长什么样”：段序 A/B/D/C/R、不变量、事件与账本；具体客户端由适配器对接（契约 §11 规划）；harness 不依赖任何宿主 UI | 未在目标宿主实测共存前不宣称兼容；冲突时按“模式二选一” |
| 模型无关 | 三个 provider 预设 `mock / openai / mimo`；协议差异收在 provider 层：MiMo 用 `max_completion_tokens` + `thinking.type=disabled`，cached 字段按 5 种候选名依次匹配；`prefix_manifest_hash` 含 model_profile 与 adapter_version，换模型 = 新前缀键 | 一份上下文只绑一个主模型，禁止两个模型同时读写；换模型必须显式交接（冻结旧状态 → 新 run 绑新模型） |
| 压缩器可插拔 | GSA 不做压缩算法；压缩器（宿主默认 / 外部实现 / 自带）只能以“摘要 + 归档范围声明 + 指针 + 哈希”的事件接入；接入后仍由 GSA 管预算、双字段审计、导出恢复 | 部分实现为独占式，或检测到别家就让位；出口改 payload 可能被识别为压缩代理 → 按模式二选一（契约 §2.4），不宣称兼容 |
| 状态可搬移 | 一次 run 导出为 zip：`manifest.json`（`magic: gsa-state/1`、`harness_sha`、`conversation_id`、`turn_done`、`cap`、`prefix_hash`、逐文件 sha256+bytes）+ 状态 / 冷日志 / 事件 / 报告 / 图库分区 / 原图 blob；`import` 逐文件验 sha256，目标已有状态默认拒绝（`--force` 才覆盖），导入后可从下一轮续跑 | 默认不静默同步；跨设备只走离线导出 / 导入；不搬模型凭据与 API key |
| 规则与实现分离 | 不变量写死在契约（前缀冻结、只追加、预算先扣后发、Fail-Closed）；水位、预算、tokenizer、图片与图库上限全是 CLI 参数，并逐轮写进事件 | 参数不同即口径不同：报告必须写当次参数与 harness hash；旧 run 不追改 |
| 本地用户态优先 | 纯用户态运行，不依赖 Root / Shizuku / 无障碍 / 系统代理 / 支付账户；威胁模型只覆盖自家 bug 与误配置 | 不防恶意插件、子进程绕过或对抗级攻击（见 §7） |

上面“状态可搬移”那一行的 `manifest.json`，`runs/catsdemo` 实际导出时长这样（sha256 截断）：

```json
{
  "magic": "gsa-state/1",
  "harness_sha": "2c2297bf6fdb037e",
  "conversation_id": "conv-b0be92e8298b",
  "turn_done": 127, "cap": 800, "prefix_hash": "c3b9c361fe6f9428",
  "files": {
    "state.json":       {"sha256": "480109b0…", "bytes": 77686},
    "events.jsonl":     {"sha256": "c2a44526…", "bytes": 204406},
    "album/_index.tsv": {"sha256": "180d7f6a…", "bytes": 178}
  }
}
```

`import` 按 `files` 逐个校验，任一 sha256 不符直接拒绝；恢复后可接着下一轮跑，不重复已做轮次。

---

## 3. 核心架构（一眼版）

```text
[A 稳定前缀]    System Prompt + 工具表（字节冻结，保护前缀缓存）
[B 已提交历史]  已完成轮次/run 的合法消息序列（只追加）
[D_N 当前输入]  当前用户输入
[C_N 当轮动态]  状态卡 / 摘要索引 / 检索片段（易变，放尾部）
[R_t 当前工具]  assistant(tool_call) ↔ tool(tool_result)（当前 run 内保留）
```

### 每一段谁能改、活多久

| 段 | 内容 | 生命周期 | 规则 | 与缓存的关系 |
|---|---|---|---|---|
| A | System Prompt + 规范化工具表（按 name 排序、canonical JSON、UTF-8 NFC，无时间戳/轮数/心情） | 整个会话 | 只允许显式换前缀，生成新的 `prefix_manifest_hash` | 缓存根基；字节冻结才可能命中 |
| B | 已完成轮次的合法消息 | 只追加 | 不删不改；压缩时允许一次显式前缀重建，结果折进状态卡 | 每轮延长一段，前缀仍连续 |
| D_N | 当前用户输入（含本轮图片摘要） | 本轮 | — | 接在 A+B 之后 |
| C_N | 状态卡、回查 / 检索片段、图片集块 | 仅本轮（turn-ephemeral） | 每轮可换，不写回 B | 放 D 之后：下一轮删掉它，A+B+D 仍连续 |
| R_t | 当前 run 的工具调用与结果 | 当前 run（run-ephemeral） | run 内只追加、成对出现、保持时序 | 在 D 之后；run 结束再归档 |

不变量（完整版见契约 §2.2）：

- `prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version)`；任一项变 → 新前缀键，不混用旧缓存。
- C 必须在 D 之后；R 必须在 D 之后，且 tool_call / tool_result 成对、只追加。
- 缓存有效边界只诚实声明到 D（及 A/B 已追加部分），不吹“全序列命中”。
- 轮结束后的归档：不压缩时 D 原样追加进 B、C 丢弃；压缩时状态卡 / 摘要与归档范围声明作为一个事件提交，重建成本单独记账。

### 什么时候压缩：算账，不是到点就压

```text
sent > limit                                → cap_hard    （必须压）
sent >= soft 且 (H−L)·d·R_剩余 > H·coeff    → econ_gate   （划算才压）
否则                                        → below_gate  （不压）
```

- `limit = cap / max(1 + margin, calib.max_ratio)`（`margin` 默认 0.10）；`soft = 0.75·limit`，`low = 0.55·limit`。
- `H` 是触发时的占用，`L` 是压完的目标，`d` 是缓存输入折扣（默认 0.1），`R_剩余` 是到下次重建的预计轮数，`coeff` 是重建系数。回本条件约为 `10H / (H−L)` 轮。
- 一旦触发就一次压到 `low`（或 B 空），不做“超一点压一条”；`cap_hard` 若每轮都触发，会被判为配置不可行（`cap_too_tight_for_compaction`）并停下，不空转。
- 状态卡硬上限 `min(cap·0.35, 可压缩空间 / 2)`，下限 80 tokens；金丝雀永不裁；其余按 `未决阻塞 > 路径/ID/数字 > 最近变更 > 叙述` 填满。
- 发送前 Guard：`sent ≤ hardCap`、前缀 hash 匹配、状态卡版本合法、预算预留通过。失败按阶梯 `trim_card → escalate_cap（有硬顶，默认 2×cap）→ stop`；前缀 hash 变化不降级，直接停（Fail-Closed）。真实运行一律 `--degrade stop`。
- 拆分“发送前估算”与“发送后真实”：`sent_tokens` 是本地估算，另记 API 返回的 `api_prompt_tokens` 与偏差；`calib.max_ratio` 用最近窗口内的最大偏差比自适应收紧 `limit`。

> 现状：以上布局、压缩、Guard 在 `experiments/harness.py` 里已实现，并由 107 条单测与 9 个 run 的 `verify` 固定。`R_t` 工具尾在最小 harness 中留桩（不调真实工具）；`src/` 目录（适配器、后台摘要、子代理等）尚未开始，契约 §11 是规划。

---

## 4. 五个核心原则

| # | 原则 | 具体做法 | 现在拿什么证明（harness） |
|---|---|---|---|
| 1 | 单会话永续 | 对外只有一个 `conversation_id`；压缩和检查点都发生在内部，不强制新窗、不让用户手贴交接卡 | 1000 轮 mock run 全程同一 `conversation_id`；`cli verify` 查 `conversation_id` 全程一致 |
| 2 | API 出口硬裁剪 | 每次请求前裁剪：A 冻结、B 只追加、易变内容放尾部；`sent ≤ limit` 是硬上限 | `t1000` 逐轮 `sent_tokens ≤ limit`（最大 709 / 727）、`verify` 通过；事件逐轮记 `raw_tokens / sent_tokens / limit` |
| 3 | 外置记忆，不把模型当硬盘 | 热上下文 / 状态卡 + 摘要 / 冷日志三层；旧原文落 `cold.jsonl`，按指针回查，片段 ≤ 500 tokens 且仅本轮 | `t1000` 冷日志 probe 开注入 4/4 命中，`--recall-max-tokens 0` 重跑 0/4（消融）；仍是 mock |
| 4 | 防自证闭环 | 记录裁剪前 `raw_tokens` 与发送前 `sent_tokens`，再与 API `usage` 对账；缺字段标 `MISSING`；摘要只抽硬事实、模型只润色 | 真实模式记 `api_prompt_tokens / deviation_pct / cached_tokens`；mock 一律 `MISSING`，不拿估算冒充实测 |
| 5 | Fail-Closed 但有边界 | 超预算、前缀不匹配、配置不可行 → 停发或显式降级，绝不静默回退完整历史；每步降级单列记账 | `--degrade stop` 下 `strict350` 第 1 轮判 `cap_too_tight_for_compaction` 并停止；`prefix_changed` 直接 `stop` |

原则不是口号——每条都写清了“最常见的偷懒做法”，以及系统里**具体由哪段机制拦**：

| # | 原则 | 最常见的违反形态 | 系统里挡它的东西 | 出现什么就算违约 |
|---|---|---|---|---|
| 1 | 单会话永续 | 聊到阈值就开新窗，或让用户复制交接卡再开一个会话 | 单一 `conversation_id`；压缩 / 冷热切换在内部完成；`verify` 第 3 条查一致 | run 里出现第二个 `conversation_id`，或文档要求用户“开新会话续聊” |
| 2 | API 出口硬裁剪 | 只估算、不设硬上限；或“超一点先发出去” | `sent ≤ limit` 硬上限；`cap_hard` 强制触发；发送前 Guard 再查一遍 | `events.jsonl` 出现 `sent_tokens > limit`，或 `state.totals` 的 `blocked / real_over` 不为 0 |
| 3 | 外置记忆 | 历史全塞；或检索结果一轮轮回流，越查越胖 | 旧原文只进 `cold.jsonl`；回查片段 ≤ 500 tokens 且受本轮余量约束；检索块仅本轮，不写回 B | 回查块进了 `history`；`injected_tokens` 超 `--recall-max-tokens` |
| 4 | 防自证闭环 | 把本地估算写成 `usage`；缺字段填 0；自算“等效命中率” | `sent` 只作估算；另记 `api_prompt_tokens` 与偏差；`cached` 只认 API 字段，缺就 `MISSING`；偏差大自动收紧 `limit` | 报告里 `api_prompt_tokens` 非空但 `usage_source ≠ api_usage`；把 `MISSING` 写成 0 |
| 5 | Fail-Closed 有边界 | 出错时静默回退到“全历史直发”，看起来还能聊 | Guard 阶梯 `trim_card → escalate_cap（受 --max-escalations 与 2×cap 硬顶）→ stop`；前缀 hash 变直接 `stop` | `degraded` 无记录却继续发送；或该停时没停 |

原则之间打架时的优先级是 **Fail-Closed > 硬上限 > 连续性**：宁可停，也不超发、不回退、不糊弄。`strict350`（cap=350、`--degrade stop`）第 1 轮就判配置不可行（`need_cap=377`），0 轮发出——这就是“停”的样子，而不是偷偷压到一半继续跑。

压缩与缓存也打架：压缩会重建前缀、一次性丢掉这一段缓存，所以必须过经济学门禁 `(H−L)·d·R > H·coeff` 才动手；不划算就顶着，哪怕已经过了 `soft`。

---

## 5. 它不是什么

| 容易误解成 | 实际是什么 | 如果你要的是那个 |
|---|---|---|
| 单纯的上下文压缩工具 | 压缩只是可插拔的一环（宿主默认 / 外部实现 / 自带）。GSA 管外圈：会话外壳、出口预算、双字段审计、状态恢复；自己不做压缩算法 | 压缩算法本身：看 [RELATED_WORK.md](docs/RELATED_WORK.md) 里的相邻实现 |
| “让模型无损记住每个字”的神话 | 摘要有损是物理事实。只承诺三件事：丢之前留指针、关键事实带证据锚定、缺数据标 `MISSING` | 逐字原文：`cold.jsonl` 保留着，但只能按指针、有上限地取回 |
| 自动交易 / 自动支付 / 手机点按外挂 | 不碰验证码、下单、支付、账号凭据；威胁模型也不覆盖这些 | 自动化执行：不在范围 |
| 堆多 Agent、向量库、WAL/CAS/DAG 的 PPT 工程 | 契约把这些明确列为不做（§1.1 / §12）；最小 harness 就是几个 Python 文件 + 数据，标准库为主，`tiktoken` 可选 | 企业级编排 / 重型框架：V1 不做 |
| 靠编造命中率与节省倍数制造热度的仓库 | 目前 **0 条真实 API 数据**；mock 的数字全部标 `simulated` / `fixture`，不冒充实测 | 有数字背书的方案：等 real50 和黄金集 |
| 现在就能装上用的产品 | 只有 Phase 0 的最小实验 harness（`experiments/`，mock 模式跑通管道，7 个套件 107 条单测）+ 5 命令 CLI；`src/` 未开始，`R_t` 是桩 | 生产可用的外壳：还没有，这是 Phase 1–3 的事 |

**四个自查，判断它是不是写给你的：**

- 你正在做**本地长会话 / 跨宿主会话续接**，并且想要一个能逐轮审计的出口 → 是目标读者；先读 §3 与契约 §2，再 `cd experiments && python3 tests_p0.py`，以及 10 轮 mock smoke（命令见 [`experiments/README.md`](experiments/README.md)）。
- 你只想要**更省 token 的压缩算法** → 不该看这里；GSA 不做压缩，压缩器是可插拔的一环。
- 你想要**装上就能用的成品** → 还没有；目前可交付的是 harness、协议、单测与演示 run。
- 你想要**安全沙箱 / 防对抗绕过** → 不在威胁模型内（见 §7）。

---

## 6. Roadmap

| Phase | 目标 | 交付物 | 出口判据 | 现状 |
|---|---|---|---|---|
| 0 | 最小可观测出口 | 出站裁剪 + raw/sent 双字段 + 发送前 Guard + 预算预留 + 手动状态卡 + 导出 / 恢复 | 5 条真实任务对照，落真实 API `usage`，产出第一张 `raw` vs `sent` 对账表 | harness / CLI / 单测 / mock 演示齐；**0 条真实 API 数据**，real50 未跑 |
| 1 | 单会话连续性 | 内部检查点 / 压缩（压缩器可插拔，默认留桩）；状态卡保留人格 / 关系 / 项目事实与证据指针 | 长跑不断代；压缩能回本；重启可恢复 | 单会话、压缩门禁、断点续跑已在 harness（mock 1000 轮）；真实模型未验 |
| 2 | 记忆与恢复 | 冷日志抽硬事实、摘要证据锚定、索引 / 备份 / 恢复、子代理限长回传 | 金丝雀与冷日志 probe 能回取；中断可续、不重复扣费 | 冷日志回查 + 证据锚定已做（mock 4/4 vs 0/4 消融）；后台蒸馏、子代理未开始 |
| 3 | 工程外骨骼 | 多适配器、黄金集回归（30–50 条长会话）、多 SA 编排 | 仅在前置验证通过后 | 未开始 |

**发版门禁**：修完阻断最小闭环的 P0 + 跑出真实 `usage`，即发 `v0.1-alpha`；不要求修完所有已知 bug。

**Phase 0 进展（2026-12-28，harness v1.7）**：`experiments/` 在 mock 下跑通 10 / 50 / 1000 轮，以及 5 个图片场景（9 / 5 / 126 / 127 / 127 轮）；7 个测试套件共 **107 条**单测全过（`tests_p0` 52、`tests_cli` 6、`tests_image` 11、`tests_image_set` 8、`tests_image_album` 9、`tests_image_table` 11、`tests_image_cats` 10），9 个 run 的 `cli verify` 均 11/11（`strict350` 演示第 1 轮即停，无 `state.json`）。对外入口是 `experiments/cli.py`（`run / status / verify / export / import`）。

| 版本 | 做了什么 | 证据（全部 mock） |
|---|---|---|
| v1.1–v1.2 | 4 个 P0：经济学门禁与状态卡硬预算、真实 usage 对账、冷日志回查、Guard 降级出口；补 AB 前缀连续性、滚动窗口标定、cached 多供应商映射、回查硬上限与 untrusted 标记、cap 升级硬顶、状态卡 `fact_id / evidence_hash` 锚定 + 拒入、单写锁与崩溃恢复、`--tokenizer tiktoken`、冷日志专属 probe 与 `--recall-max-tokens 0` 消融 | `tests_p0.py` 52 条；`tight500` / `t50` / `t1000` / `strict350` |
| v1.2.1 | `--provider mimo` 预设（小米 MiMo，OpenAI 兼容；请求体差异与价目见协议 A.9） | 未发过真实请求 |
| v1.3–v1.5 | 图片：原图不进请求、摘要常驻（v1.3）→ 同轮多图合成有界图片集（v1.4）→ 图库常驻磁盘 + `image_find` 找回（v1.5） | `tests_image` 11 / `tests_image_set` 8 / `tests_image_album` 9；`imgdemo` / `setdemo` / `albumdemo` |
| v1.6–v1.7 | 图库有界：语义表落盘不进上下文、热区 64、原图 96 + 按表转述（v1.6）→ 表按 `cat` 分类分区、先目录再读单类（v1.7）。完整说明见下面「你的图片去了哪里？」一节 | `tests_image_table` 11 / `tests_image_cats` 10；`gcdemo` / `catsdemo` |

**下一步是 real50**：在此之前本仓库没有任何真实 API 数字，`cached` 与 `api_prompt_tokens` 一律记 MISSING。

---

## 你的图片去了哪里？

<h1 align="center">0 字节</h1>

<p align="center"><sub>每次对话请求里携带的原图字节</sub></p>

一张图进来之后，系统里只留下三样东西：**磁盘上的一份原图 blob**、**上下文里的一行文字摘要**、**图库表里的一行记录**。原图只在两个时刻被真正看一眼：生成摘要时，以及模型明确要求回看时——此后每一次请求带的是文字，不是像素。

### 一张图是怎么走的

```text
原图 ── sha256 ──▶ images/blobs/<sha16>.png        磁盘常驻，字节永不进请求
        │
        ├─ ① 摘要 ─────▶ 本轮 D0 与后续 history     一行文字，≤ 80 tokens
        ├─ ② 同轮 ≥2 张 ▶ 图片集 set-<n>             一个块 ≤ 200 tokens，最多展开 8 张
        └─ ③ 入库 ─────▶ album/<cat>.tsv 一行        磁盘账本，不进上下文

模型按需调取（宿主侧工具，不占 A 段前缀、不改 TOOLS）：
  image_find(mode="cats")            → 分类目录：每类一行，≤ 120 tokens，不读分区
  image_find(cat="发布", query="…")  → 只打开 发布.tsv 检索，命中块 ≤ 160 tokens
  image_probe(id)                    → 原图在盘：细读原图；已清理：按表行转述
                                       两种都是 ≤ 200 tokens、整 run ≤ 8 次、用完即弃
```

### 每一步的硬上限

| 环节 | 进上下文的内容 | 上限 | 落盘位置 |
|---|---|---|---|
| 收图 | — | — | `images/blobs/<sha16>.<ext>`（同图只存一份，重传认回原编号） |
| 摘要 | `[图片摘要·文字版·原图未随请求发送] [img-1] att://<sha12>` + 摘要 | ≤ 80 tokens | 随本轮进 `history`；记录进 `state.images` |
| 图片集 | 整行摘要 → 放不下退成 `[id] att://<sha12>` → 再放不下只计 `…余下 k 张` | 整块 ≤ 200 tokens、最多展开 8 张 | 成员全部入账，未展开的照样能按 id 回看 |
| 图库表 | 不进上下文 | 0 tokens | `album/<cat>.tsv` + 每类一行的 `album/_index.tsv` |
| `image_find` | 命中的少数几行，仅本轮 | 目录 ≤ 120；命中块 ≤ 160（top-5），单行 ≤ 30 | 不写 history / cold / 状态卡，下一轮即消失 |
| `image_probe` | 原图细读，或表行转述，仅本轮 | ≤ 200 tokens（且 ≤ 本轮余量）；整 run ≤ 8 次 | 不写回任何历史 |

**一次请求里到底带什么**（`[A 稳定前缀] [B 已提交历史] [D0 本轮输入 + 摘要] [C 状态卡]`）：
原图字节 **0**（每个事件 `images.bytes_sent` 恒为 0）；状态卡里 **0 条** `att://`；语义表 **0 行**——只有 `image_find` 那一轮，命中的那几行才以有界块出现在 D 里。

### 图库越攒越大，为什么不爆

| 机制 | 数值 | 效果 |
|---|---|---|
| 语义表是唯一账本 | 一图一行：`编号 / id / sha / 标签 / 摘要 / 状态` | 不进 A/B/状态卡/D0；每轮只追加变化行，单类数据行超过 `max(50, 2×该类有效行)` 才整类压实重写 |
| 热区 | 最近 **64** 条 | `state.images` 恒定 ≤ 64 条（≈ 29 KB），`state.json` 不再随图库张数线性涨 |
| 原图缓存 | 最近 **96** 张 | 更老的删原图、**保留表行**（状态 `purged`），释放磁盘；回看时按摘要转述，编号/标签不丢 |
| 分类分区 | 值班 / 告警 / 发布 / 监控 / 其他 | 先 `mode=cats` 看目录（每类一行），再 `cat=<类>` **只打开那一个分区文件**；`rows_scanned` 只计该类 |

旧版本 run 兼容：v1.6 的单表 `album.tsv` 续跑时自动迁成分区（旧文件留作 `album_legacy.tsv`），v1.5 只有 `state.images` 的旧 run 也自动迁表；无表的旧快照 `verify` 仍 11/11。

### 示例：三张图（mock fixture）

| 监控面板 `img1.png` | 发布单 `img2.png` | 值班表 `img3.png` |
|---|---|---|
| ![监控面板](experiments/data/images/img1.png) | ![发布单](experiments/data/images/img2.png) | ![值班表](experiments/data/images/img3.png) |
| 摘要（入上下文）：`监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h` | 摘要：`发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30` | 摘要：`值班表截图：主值班 ops-7，备份 ops-9，窗口 11-30` |
| `image_probe` 回看 → `第三行按钮文字：rollback（回滚）` | `image_probe` 回看 → `状态：pending（待审批）` | 图片集 `set-1` 里 `image_probe` 回看 → `backup：ops-9（备份）` |

三张一起上传时合成图片集 `set-1`（见 `runs/setdemo`，整块 130/200 tokens）。

### 实测（mock fixture，cap 800）

| run | 轮数 | 场景 | 关键数字 |
|---|---|---|---|
| `imgdemo` | 9 | 单图摘要 + 2 次回看 + 同图去重 | 原图回看 2 次、同图只占一个编号 |
| `setdemo` | 5 | 一次 3 张 → `set-1` | 图片集块 130/200 tokens |
| `albumdemo` | 126 | v1.5 图库：120 张 + 4 次检索 + 1 次回看 | 状态卡 0 条 `att://`；最大 sent 711/727；`AB-097`→`img-97`（106/160）、`#42`→`img-42`（107/160）、`回滚窗口 48h` 命中 5 展开 2（155/160）、`火星探测计划` 查不到 |
| `gcdemo` | 127 | v1.6 语义表 + 热区 + 原图 GC | 120 行；热区 64 / 冷 32 / 清原图 24；表 200 数据行 46.7 KB；原图 96 张 18.1 KB；`state.json` 75.8 KB（`images` 28.8 KB，v1.5 为 45.4 KB）；最大 sent 714/727；T127 已清理的 `img-1` 走表转述 120/200 tokens |
| `catsdemo` | 127 | v1.7 分类分区：3 类 | 发布 50 / 值班 45 / 告警 25；T121 目录 99/120（`rows_scanned=0`）、T122 值班 159/160（扫 45）、T123 发布 156/160（扫 50）、T124 告警最近 124/160（扫 25）、T125 全库 141/160（分布 3 类）；最大 sent 671/727 |

### 边界（不能吹的部分）

- **全是 mock**：摘要与细读来自任务里的 `caption` / `image_detail`（`summary_source="fixture"`），不是视觉模型认出来的；真实视觉分支（`--provider openai|mimo`）只写了请求构造，没跑过。上面的“0 字节”是账本保证，真实 API 尚未实测。
- **检索是关键词不是语义**：`keys` 与 `image_find` 用确定性关键词打分（ASCII 词 + 中文二元组，编号串精确命中加分），同义改写查不到；`cat` 按规则先命中先得，不是聚类，分错不会自动纠正（仍可全库检索）。
- **表只增不删**：没有删图 / 归档接口；原图有上限（96），表行一直保留。
- **删了原图只剩一行**：`purged` 行只能按摘要转述，回答不了摘要之外的细节。
- 细节、参数、事件字段与每一条测试的断言见 [`experiments/README.md`](experiments/README.md) 与协议 [A.10–A.14](docs/THOUSAND_TURN_PROTOCOL.md)。

---

## 7. 已知边界（诚实声明）

| 类别 | 边界是什么 | 现在怎么处理 / 被什么约束 |
|---|---|---|
| 模型物理极限 | 单次窗口有物理上限；“聊一辈子”靠外置记忆与内部检查点，不靠无限输入。摘要与压缩必然有损，上下文过长会注意力稀释、出幻觉 | 状态卡证据锚定 + 冷日志回查兜底；摘要只抽硬事实、模型只润色；不承诺零失误；后续靠黄金集与长跑持续测 |
| 数据口径 | 目前**没有任何真实 API 数字**；mock 的 `usage` 是估算（`usage_source=simulated`），`cached_tokens` 与 `api_prompt_tokens` 一律 `MISSING` | 报告与文档里 mock 数字都标 `simulated` / `fixture`；真实结论只认 `api_usage`；`deviation_pct` 等字段留空而不填 0；结论等 real50 |
| 实验规模 | 最大 run 是 1000 轮纯文本、127 轮图库（120 张小图）；没跑过 2000 张图、没跑过真实截图 / 多工具 / 长工具输出 | 每个上限都是 CLI 参数，关键值逐轮写进事件或 state（`cap / limit`、`state.album.hot_max / keep_blobs` 等）；不把 mock 规模外推成生产容量 |
| 威胁模型 | V1 只防自家代码 bug、误配置、异常回退；**不防**恶意插件 / 子进程绕过、对抗级攻击；无系统级沙箱 | 不吹“安全隔离”；纯用户态；路径白名单、TOCTOU 等写入契约（部分尚未实现） |
| 实现进度 | 代码只有 `experiments/` 的 harness 与 CLI；`src/` 适配器、后台摘要、子代理协议、黄金集未开始；工具尾 `R_t` 在 harness 里是桩 | 契约 §11 / §12 是规划，不与现状混写；`verify` 只查已有 run 的账本一致性，不代表功能完备 |
| 外部共存 | 某些压缩实现是独占式，或检测到别家就让位；GSA 未在目标宿主实测共存前**不宣称兼容** | 契约 §2.4 写死“模式二选一”；[RELATED_WORK.md](docs/RELATED_WORK.md) 只记 2026-12-28 快照的公开事实 |
| 自检范围 | `cli verify` 的 11 条查的是账本一致性（超限、前缀、锚定、图片、图库等），不证明回答正确，也不替代真实任务评测 | 真实 `usage` 的 real50 与后续黄金集才是验收；probe 的 `in_answer` 只查事实串是否出现，仍需人工看 `answer_excerpt` |
| 依赖与运行 | 纯 Python 3 标准库（`tiktoken` 可选，没装自动 SKIP）；除真实 provider 调用外不联网；只在 Linux 沙盒里跑过 | 不宣称跨平台；单机顺序跑——单写锁只挡并发写者，不防多进程“读-改-写”竞争（见 Known Bugs 6） |

**已知 bug 快照（不阻塞 real50，逐条见 [`experiments/README.md`](experiments/README.md) Known Bugs 1–12）：**

| 类别 | 编号 | 症状 | 影响 |
|---|---|---|---|
| 账本 / 流程 | 1、3、5、6 | probe 作答只记 `in_answer`、未自动评分；重试 / 失败请求只记次数、未入预算；锚定只覆盖“模型提案改卡”缺输入通道，mock 下 `card_rejected` 恒 0；单写锁不防多进程读-改-写 | probe 结论要人工看 `answer_excerpt`；真实成本可能高于报告累计值 |
| 结构 | 4 | 工具尾 `R_t` 未实现（当前任务无工具调用） | 接工具时 `R` 必须放 D 之后、不写回 B |
| 模拟口径 | 2 | mock 不模拟缓存，`cached_tokens` 恒 `MISSING` | 缓存命中只能在 real50 看 |
| 图片 | 7–12 | 真实视觉分支未验；细读不缓存（每次 `image_probe` 重新读，受 8 次上限约束）、摘要错字会随文字进 B；图片集只按同轮合并、未展开成员只有 id + 指针；检索是关键词不是语义；表只增不删（无 GC / 归档）、表转述只有一句摘要；`cat` 是规则不是聚类 | 都是“有界但不智能”：知道上限在哪、别把关键词当语义 |

---

## 8. 设计宣言

模型只是脑子，不是永久数据库。
记忆、裁剪、状态、恢复和审计，必须是系统。

一个会话聊到底；每次请求有边界；每个结论有证据。

三条不妥协的承诺：

- 每次发送前的上限是可计算的，不是“大概够”；
- 每条长期记忆都能追到原始证据，追不到就不收；
- 每次降级、重试、超限都被记账，宁可停下也不静默糊弄。

这些句子在代码里的落点：

| 宣言 | 落点 | 怎么查 |
|---|---|---|
| 模型只是脑子，不是永久数据库 | 记忆分三层：热上下文 / 状态卡 + 摘要 / 冷日志；状态卡只收带证据的硬事实 | `verify` 第 9 条（卡行都有 `fact_id` / `evidence_hash` 锚点）、`card_rejected` |
| 记忆、裁剪、状态、恢复、审计必须是系统 | 摘录、回查、索引、导出、恢复都是 harness 的显式步骤，不靠“模型自己记住” | `export → import` 往返后 `verify` 仍 11/11 |
| 一个会话聊到底 | 单一 `conversation_id`；压缩、冷热切换都在内部发生 | `verify` 第 3 条；`t1000` 1000 轮全程同一个 id |
| 每次请求有边界 | `sent_tokens ≤ limit`；`cap_hard` / `econ_gate` / Guard 三重闸 | `verify` 第 4 条；`t1000` 最大 709/727 |
| 每个结论有证据 | `fact_id + evidence_hash` 锚定；回查片段包 `<retrieved_log>` 标 untrusted；缺数据标 `MISSING` | `verify` 第 9 条；mock 的 `api_prompt_tokens` 恒为 null |
| 上限可计算 | `limit = cap / max(1+margin, calib.max_ratio)`，`soft = 0.75·limit`、`low = 0.55·limit` | 事件逐轮记 `cap / limit / sent_tokens / raw_tokens` |
| 追不到就不收 | 证据不在账的卡行拒绝写入，计入 `card_rejected` | `tests_p0.py` 锚定 5 条 |
| 宁可停下不糊弄 | `--degrade stop` 下前缀变化或配置不可行直接停 | `strict350` 第 1 轮停发（`need_cap=377`）；`prefix_changed` 直接 `stop` |

## License

MIT — 见 [LICENSE](LICENSE)。

## 写在最后

至此readme完结，如果你在未成型之前就看到了这个，很欢迎您留下宝贵的意见，我是一个高中生，这是我花了一个月构建的框架，接下来一个月我将重点在保证数据真实的情况下验证是否正确，感谢您看到这里
