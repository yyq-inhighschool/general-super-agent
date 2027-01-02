# general-super-agent

<p align="center">
  <a href="README.md">🇨🇳 简体中文</a> |
  <a href="README.zh-TW.md">🇨🇳 繁體中文（中国台湾）</a> |
  <a href="README.en.md">🇬🇧 English</a> |
  <a href="README.fr.md">🇫🇷 Français</a> |
  <a href="README.ja.md">🇯🇵 日本語</a> |
  <a href="README.ko.md">🇰🇷 한국어</a>
</p>

> **让一个对话聊一辈子：不换窗、不丢连续感、API 出口永远有界、不炸缓存。**

面向本地 Agent 的**跨宿主会话外壳 + 出口治理层**。

对外，用户只面对一个持续会话；对内，每次发往 LLM API 的请求都经过硬裁剪、预算预留与逐轮审计；记忆外置、冷热分层、按需回查，状态与日志可导出、可备份、可迁移。

**主体结构**：**会话外壳 + 可迁移状态 + 可对账出口 + 最小 Guard**；压缩器可插拔——宿主默认、外部实现或 GSA 自带压缩均可接入。相邻实现与共存边界见 [docs/RELATED_WORK.md](docs/RELATED_WORK.md)，机制对照见 §3.5。

![Status](https://img.shields.io/badge/status-design%20manifesto-orange)
![Stage](https://img.shields.io/badge/stage-pre--mvp-lightgrey)
![Claims](https://img.shields.io/badge/claims-none%20until%20verified-red)
![Scope](https://img.shields.io/badge/scope-local%20control%20plane-blue)

> **Status: Design Manifesto / WIP Placeholder.**
> 本仓库当前处于架构收敛与 MVP 前阶段，尚无生产可用的成品（可运行的是 `experiments/` 里的最小 harness）；**数字只在「当前实测状态」一节给出**，且必须同时给 `r`/`r*`/`Δ` 符号与轮次、标明 n 与价目结构，**不外推、不宣称超出实测范围的省钱或命中率**（口径见该节「限制」）。
> 未来所有指标必须来自真实 API `usage`、原始日志与可复现脚本；不编数据、不滑窗挑样本、不混模型口径、不手改日志。

**这份 README 怎么看**

| 想了解 | 看哪里 |
|---|---|
| 整体思路、边界、现在做到哪 | 本文件 §1–§10 |
| 出口布局、不变量、记忆分层、Fail-Closed 的正式口径 | [docs/V1_CONTRACT.md](docs/V1_CONTRACT.md) |
| 千轮实验怎么验、每个版本改了什么（附录 A.1–A.15） | [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.md) |
| 可运行的 harness、单测、演示 run、参数 | [experiments/](experiments/) |
| 外部基准适配器（LongMemEval，对标 billion-context 的 1500 题） | [benchmarks/](benchmarks/) |
| **接手指南（能做什么 / 别碰什么 / 怎么跑）** | [CONTRIBUTING.md](CONTRIBUTING.md) |
| 图片这条线（摘要 / 图片集 / 图库 / 分类分区） | 本文件「你的图片去了哪里？」一节 + 协议 A.10–A.14 |
| 逐条审阅意见与回应（2026-12-29） | [docs/REVIEW-2026-12-29.md](docs/REVIEW-2026-12-29.md) |
| real50 预注册验证方案（外部参考案例、三组对照、通过门槛） | [docs/REAL50_PREREG.md](docs/REAL50_PREREG.md) |
| 状态怎么导出、恢复、崩溃续跑 | 「导出、恢复与崩溃续跑：真正能带走的东西」一节 + [experiments/](experiments/) |

> 注：`docs/` 下 6 份文档与 `experiments/README.md` 均另有全文翻译，文件名在 `.md` 前加语言后缀（如 `V1_CONTRACT.en.md`、`.zh-TW.md`、`.fr.md`、`.ja.md`、`.ko.md`）；各语言 README 的链接指向对应语言版本。

<details>
<summary>本文目录</summary>

- [先对齐几个词](#先对齐几个词)
- [1. 为什么需要它](#1-为什么需要它)
- [2. 为什么叫 General](#2-为什么叫-general)
- [3. 核心架构（一眼版）](#3-核心架构一眼版)
- [导出、恢复与崩溃续跑：真正能带走的东西](#导出恢复与崩溃续跑真正能带走的东西)
- [4. 五个核心原则](#4-五个核心原则)
- [当前实测状态（2026-01-01，全部真 API）](#当前实测状态2026-01-01全部真-api)
- [5. 它不是什么](#5-它不是什么)
- [6. Roadmap](#6-roadmap)
- [你的图片去了哪里？](#你的图片去了哪里)
- [7. 已知边界（诚实声明）](#7-已知边界诚实声明)
- [8. 设计宣言](#8-设计宣言)
- [9. 显式开关、临时 GSA 与出错提示（设计，尚未实现）](#9-显式开关临时-gsa-与出错提示设计尚未实现)
- [10. 常见追问（FAQ）](#10-常见追问faq)
- [License](#license)
- [写在最后](#写在最后)

</details>

---

## 先对齐几个词

后面会反复用到这些词，先用大白话说清：

- **出口（egress）**：指 GSA 发往 LLM API 的那一个请求（HTTP body / messages）。不是模型的输出，也不是网络代理。
- **出口裁剪**：发送前把这次请求改到硬上限以内：固定 A、追加 B、把易变内容放到最后一轮 D 的尾巴 C，必要时把旧轮次折进状态卡与冷日志。它是一段同步函数链（见 §3.2），不是独立服务。
- **A / B / D / C / R**：A = 冻结的 System + 工具表；B = 已提交历史（只追加）；D = 本轮用户输入；C = 状态卡、回查片段、图片块（仅本轮，放 D 之后）；R = 当前 run 的工具调用与结果。
- **状态卡（state card）**：一小段结构化事实（金丝雀约定、路径、编号、未决阻塞），每条带 `fact_id` 与证据哈希；它是被折叠旧轮次的“摘要”，不是模型随手写的散文。
- **冷日志（cold.jsonl）**：被折叠的旧原文，只存在本地磁盘；模型只能按指针、有上限地回查，不会随每轮请求重发。
- **Fail-Closed（出错即停）**：当系统不能确认“这次发送满足上限且前缀一致”时，默认**不发**并记录原因，而不是退回完整历史硬发。反义词是 Fail-Open（出错也照发）。
- **经济学门禁**：主动压缩前先算账——只有“压缩省下的缓存费 × 剩余轮数 > 重建前缀的一次性成本”才动手；不划算就等 `sent > limit` 的硬触发（§3.3）。
- **tiktoken**：OpenAI 开源的 BPE 分词器（如 `cl100k_base`），能把文本编码成 token 序列来计数。GSA 默认用 `char` fallback 粗估（**1 字符 ≈ 0.6 token 只是兜底常数，不是通用换算；中文、英文、代码都不同**），`--tokenizer tiktoken` 时才启用它；真实模式必须以 API `usage` 标定 `calib`，`sent_tokens` 只是发送前护栏。
- **GSA 节点 / 临时 GSA**：计划中的用法（尚未实现）：临时 GSA 从主 GSA 的某个记忆节点分叉出来工作，结束后不把临时记忆并回主 GSA（§9）。

---

## 1. 为什么需要它

长对话 Agent 最终都会撞上四堵墙：

1. **上下文线性膨胀**：每轮都重发历史，第 N 轮的请求带 N−1 轮的内容，累计消耗是 O(N²)。窗口再大也只是把撞墙时间往后推，不改变这条曲线。
   - GSA 的做法：每轮发送前裁剪——稳定前缀 + 已提交历史 + 当前输入 + 状态卡；旧原文留本地冷日志，不重发。
   - 落点：出站硬上限 `sent_tokens ≤ limit`，逐轮记入 `events.jsonl`，`cli verify` 校验。
2. **前缀缓存被动态内容击穿**：缓存要求前缀逐字节相同。只要 System Prompt 里混进时间戳、轮次、心情或当前状态，或者把状态卡塞进 system，每轮前缀都变，Prefix/KV Cache 整段作废，后端按全价重算。
   - GSA 的做法：A 段（System + 工具表）字节冻结；状态卡、检索片段等易变内容一律放在最后一轮 user 消息的 D 之后。
   - 落点：`ab_continuity`（`first / same / extend / rebuild`）逐轮记账；`rebuild` 只允许在压缩轮。
3. **记忆不是变脏就是变丢**：摘要一压，关键路径 / ID / 返回码最先丢；为了找回又做检索，检索结果一轮轮滚进上下文，变成新的垃圾；更糟的是模型会自信地编出不存在的路径和编号。
   - GSA 的做法：状态卡只收有证据的事实（`fact_id` + `evidence_hash`，证据不在账就拒入）；冷日志按指针回查，片段仅本轮、带 untrusted 标记。
   - 落点：`verify_card()`、`card_rejected`、`cold.jsonl`、`--recall-max-tokens`。
4. **为了不炸只能不停开新窗**：用户被迫复制交接摘要、手动开新会话，“同一个它”消失，关系与项目连续性断掉。
   - GSA 的做法：对外一个 `conversation_id`；检查点 / 压缩 / 冷热切换都发生在内部，用户不感知。
   - 落点：1000 轮 harness 全程同一 `conversation_id`，不换 run、不手动交接。

> 对外，一个会话聊到底；
> 对内，每次请求有边界；
> 记忆外置、按需回查；
> 缓存、状态、失败路径全部可审计。

---

## 2. 为什么叫 General

不是“什么都能干”的 General，而是**通用外壳**：把会话外壳、预算、审计和恢复与具体宿主、模型、应用解耦。下面按 6 个维度说明，每个维度都写清“做法”和“不承诺的边界”：

**① 跨宿主**
- 做法：契约只定义“出口长什么样”——段序 A/B/D/C/R、不变量、事件与账本；具体客户端由适配器对接（契约 §11 规划）；harness 不依赖任何宿主 UI。
- 不承诺：未在目标宿主实测共存前不宣称兼容；冲突时按“模式二选一”。

**② 模型无关**
- 做法：provider 预设 `mock / openai / anthropic`（v1.8 起）。OpenAI 走 Chat Completions（任何 OpenAI 兼容端点改 `OPENAI_BASE_URL` 即可），Anthropic 走 Messages API（`x-api-key` + `anthropic-version`，system 单列，usage 归一）；cached 字段按 5 种候选名依次匹配；`prefix_manifest_hash` 目前只哈希 `SYSTEM + canonical_tools`（`model_profile` / `adapter_version` 属契约目标，尚未并入；换模型不会自动触发 `prefix_changed`）。
- 不承诺：一份上下文只绑一个主模型，禁止两个模型同时读写；换模型必须显式交接（冻结旧状态 → 新 run 绑新模型）。

**③ 压缩器可插拔**
- 做法：GSA 不做压缩算法；压缩器（宿主默认 / 外部实现 / 自带）只能以“摘要 + 归档范围声明 + 指针 + 哈希”的事件接入；接入后仍由 GSA 管预算、双字段审计、导出恢复。也不是“等宿主压缩”：接入外部压缩器时，压缩调用必须单列记账、受预算约束（见 §3.4，当前未实现）。
- 不承诺：部分实现为独占式，或检测到别家就让位；出口改 payload 可能被识别为压缩代理 → 按模式二选一（契约 §2.4），不宣称兼容。

**④ 状态可搬移**
- 做法：一次 run 导出为 zip：`manifest.json`（`magic: gsa-state/1`、`harness_sha`、`conversation_id`、`turn_done`、`cap`、`prefix_hash`、逐文件 sha256+bytes）+ 状态 / 冷日志 / 事件 / 报告 / 图库分区 / 原图 blob（及归档）；`import` 逐文件验 sha256，目标已有状态默认拒绝（`--force` 才覆盖），导入后可从下一轮续跑。
- 不承诺：默认不静默同步；跨设备只走离线导出 / 导入；不搬模型凭据与 API key。

**⑤ 规则与实现分离**
- 做法：**规则**是契约里不可协商的不变量——前缀冻结、B 只追加、C 放 D 之后、发送前必须 `sent ≤ limit`、证据不在账不入卡、失败默认停发。**实现**是 harness 里可调的部分——`cap`、`limit = cap / max(1+margin, calib_ratio)`、`soft/low` 水位、`--tokenizer`、图库热区与缓存上限、归档模式、分类规则。换实现（比如换分词器、换压缩器）不能违反规则；调参数不改规则，但必须在报告里记下当次参数，否则两次结果口径不同、不可比。
- 不承诺：参数不同即口径不同；旧 run 不追改；报告必须写当次参数与 harness hash。

**⑥ 本地用户态优先**
- 做法：纯用户态运行，不依赖 Root / Shizuku / 无障碍 / 系统代理 / 支付账户；威胁模型只覆盖自家 bug 与误配置。
- 不承诺：不防恶意插件、子进程绕过或对抗级攻击（见 §7）。

**状态搬移的真实 manifest 片段**（`runs/catsdemo` 导出，sha256 截断）：

```json
{
  "magic": "gsa-state/1",
  "harness_sha": "619f3b653a317464",
  "conversation_id": "conv-b0be92e8298b",
  "turn_done": 127, "cap": 800, "prefix_hash": "c3b9c361fe6f9428",
  "files": {
    "state.json":       {"sha256": "da49063a…", "bytes": 77856},
    "events.jsonl":     {"sha256": "e36dfc0a…", "bytes": 220662},
    "album/_index.tsv": {"sha256": "180d7f40…", "bytes": 178}
  }
}
```

`import` 按 `files` 逐个校验，任一 sha256 不符直接拒绝；恢复后接着下一轮跑，不重复已做轮次。

---

## 3. 核心架构（一眼版）

```text
[A 稳定前缀]    System Prompt + 工具表（字节冻结，保护前缀缓存）
[B 已提交历史]  已完成轮次/run 的合法消息序列（只追加）
[D_N 当前输入]  当前用户输入
[C_N 当轮动态]  状态卡 / 摘要索引 / 检索片段（易变，放尾部）
[R_t 当前工具]  assistant(tool_call) ↔ tool(tool_result)（当前 run 内保留）
```

### 3.1 每一段谁能改、活多久

**A 稳定前缀**
- 内容：System Prompt + 规范化工具表（按 name 排序、canonical JSON、UTF-8 NFC，无时间戳、轮数、心情）。
- 生命周期：整个会话。
- 规则：只允许显式换前缀，生成新的 `prefix_manifest_hash`。
- 与缓存：缓存根基；字节冻结才可能命中。

**B 已提交历史**
- 内容：已完成轮次的合法消息。
- 生命周期：只追加。
- 规则：不删不改；压缩时允许一次显式前缀重建，结果折进状态卡。
- 与缓存：每轮延长一段，前缀仍连续。

**D_N 当前输入**
- 内容：当前用户输入（含本轮图片摘要）。
- 生命周期：本轮。
- 与缓存：接在 A+B 之后。

**C_N 当轮动态**
- 内容：状态卡、回查 / 检索片段、图片集块。
- 生命周期：仅本轮（turn-ephemeral）。
- 规则：每轮可换，不写回 B。
- 与缓存：放 D 之后：下一轮删掉它，A+B+D 仍连续。

**R_t 当前工具**
- 内容：当前 run 的工具调用与结果。
- 生命周期：当前 run（run-ephemeral）。
- 规则：run 内只追加、成对出现、保持时序。
- 与缓存：在 D 之后；run 结束再归档。
- 关于时间戳 / 思考链：当前 `R_t` 是桩，尚未实现；harness 的消息只存 `role/text`，**不存时间戳、不存 chain-of-thought**，所以没有“工具调用的时间上下文”会被重读。设计上，未来接工具时也只把工具名 + 结果文本放进 R_t（思考链默认只落冷日志/事件，不进 B）；如果宿主提供链式思考，走“完整度优先”原则——冷日志留完整版，进 B 的只留可验证结果。

不变量（完整版见契约 §2.2）：

- `prefix_manifest_hash = hash(system_prompt + canonical_tools)`（当前实现；契约目标还要并入 `model_profile` 与 `adapter_version`，尚未落地）。SYSTEM 或工具表变 → 新前缀键，不混用旧缓存；换模型目前不会改变前缀键。
- C 必须在 D 之后；R 必须在 D 之后，且 tool_call / tool_result 成对、只追加。
- 缓存有效边界只诚实声明到 D（及 A/B 已追加部分），不吹“全序列命中”。
- 轮结束后的归档：不压缩时 D 原样追加进 B、C 丢弃；压缩时状态卡 / 摘要与归档范围声明作为一个事件提交，重建成本单独记账。

### 3.2 出口裁剪流程：一次请求究竟做了什么

harness 里它不是 HTTP 服务，而是每次调用模型前的一段同步函数链；如果将来包成适配器，等价接口只有“输入 → 判定 + 输出”：

```text
输入：A(system, tools) · B(history) · D0(本轮输入 + 图片摘要) · state_card · cap · 策略(soft/low/margin/degrade 阶梯)
输出：{send: true,  messages: [A..., B..., D+C], sent_tokens, folds, trigger, degraded}
     | {send: false, reason: cap_too_tight_for_compaction | prefix_changed | guard_blocked, record: 事件行}
```

一次调用按顺序走 6 步（对应 `harness.py` 主循环）：

1. **拼候选**：`sent_now = est(A) + est(B) + est(state_card) + est(D_eff) + est(R_t)`；`D_eff` 是 D0 加上本轮临时块（回查 / 图片检索 / 原图细读，均 ≤ 各自上限且 ≤ 本轮余量）。`raw_tokens` 记录裁剪前的量。**当前无工具，`R_t` 是桩（`R_TAIL_EST = 0`）；实现 `R_t` 后必须把 `est(R_t)` 同时计入 `sent_now`、`plan_fold` 与 Guard，否则工具尾会漏预算。**
2. **可行性**：`prefix + D0 + 最小卡（金丝雀）` 必须装进 `soft`，并给 B 留 40 tokens（`B_RESERVE = 40`）；装不下就是配置不可行（`cap_too_tight_for_compaction`），不会每轮空转；有升级策略时可 `escalate_cap`（受 `--max-escalations` 与 `2×cap` 硬顶），否则停。
3. **要不要压**（`cap_hard` / `econ_gate` / `below_gate`）：
   - `sent_now > limit` → **`cap_hard`：强制触发**，不看经济学，从最旧的 B 轮次开始折：原文写入冷日志、要点写入状态卡，一次压到 `low`（或 B 空）；
   - `sent_now ≥ soft` → 过经济学门禁：`(H−L)·d·R_剩余 > H·coeff` 才 `econ_gate`，否则 `below_gate` 顶着。
4. **Guard**：折叠后重算 `sent_est`；仍超 `limit` → `trim_card`（只留金丝雀）→ `escalate_cap`（如允许）→ 否则 `stop`（Fail-Closed，绝不超发）。
5. **发送**：检查 `prefix_hash` 一致且 `sent_est ≤ limit` 才调用 provider；`build_messages` / `anthropic_payload` 把 A 放 system、B 顺序放历史、D+C 放最后一条 user。
6. **对账**：API 返回后记 `api_prompt_tokens / deviation_pct / cached_tokens`，按真实比率更新标定；`upgrade` 只对真实 usage 生效。

硬约束（任何一步失败都不发送）：`sent ≤ limit` 是发送前本地估算的硬上限；真实 usage 超出 `cap` 记 `cap_exceeded_by_real_usage`，不销毁记录。

**预算口径**：`--budget-tokens` 只是**主对话预算**（只累计主对话成功响应 usage，不含视觉调用）。视觉调用单列 `vision{}` / `totals.vision_*`，次数硬帽为每张新图摘要 1 次（同图去重不重调）+ 整 run 原图细读 ≤ `--image-max-views`（默认 8；发起即占名额）；真实总账 = 主对话 + 视觉，报告必须分列并求和，不能只看 `--budget-tokens`。`--budget-tokens` 实现为**轮前闸**（每轮发送前看累计 `prompt+completion`，达到即停），最后一轮可能把累计推过线（超出 ≤ 单轮 usage），不是精确到 token 的硬帽。

### 3.3 什么时候压缩：算账，不是到点就压

```text
sent > limit                                → cap_hard    （必须压）
sent >= soft 且 (H−L)·d·R_剩余 > H·coeff    → econ_gate   （划算才压）
否则                                        → below_gate  （不压）
```

- `limit = cap / max(1 + margin, calib.max_ratio)`（`margin` 默认 0.10）；`soft = 0.75·limit`，`low = 0.55·limit`。
- `H` 是触发时的占用，`L` 是压完的目标，`d` 是缓存输入折扣（默认 0.1），`R_剩余` 是到下次重建的预计轮数，`coeff` 是重建系数。回本条件约为 `10H / (H−L)` 轮。
- **经济学门禁的白话版**：压缩会把 A+B 前缀改掉，旧缓存从头失效、下次请求按全价重建。所以只有当“压下去省下的缓存费 × 剩余轮数”大于“重建一次的成本”才主动压。例：`H=600、L=400、d=0.1、coeff=1`，若还剩 30 轮，省 `(600−400)×0.1×30=600`，重建成本 `600×1=600`，不划算 → 顶着；若还剩 50 轮，省 `1000 > 600` → 压。
- 一旦触发就一次压到 `low`（或 B 空），不做“超一点压一条”。如果压到极限（只剩金丝雀卡）仍装不进 `soft`——也就是 `cap_hard` 会每轮都触发——直接判配置不可行（`cap_too_tight_for_compaction`）并停下，不空转。
- **为什么“只读 50 轮 + 状态卡”还需要压缩？** GSA 没有固定的“50 轮窗口”参数：B 是自上次整理以来的全部已提交轮次，每轮都会变长。50 轮只是 real50 验证的规模；当 B 长到 `limit` 就必须折——折不是把旧轮丢掉，而是折成“状态卡里的几行事实 + 冷日志里可回查的原文”，这样下一次请求才真的只带很短的近期原文。压缩是“把长历史变成短状态”的动作，不是额外的窗口机制。
- 状态卡硬上限 `min(cap·0.35, 可压缩空间 / 2)`，下限 80 tokens；金丝雀永不裁；其余按 `未决阻塞 > 路径/ID/数字 > 最近变更 > 叙述` 填满。
- 拆分“发送前估算”与“发送后真实”：`sent_tokens` 是本地估算，另记 API 返回的 `api_prompt_tokens` 与偏差；`calib.max_ratio` 用最近窗口内的最大偏差比自适应收紧 `limit`。

> 现状：以上布局、压缩、Guard 在 `experiments/harness.py` 里已实现，并由 156 条单测（9 个套件）与 35 个有状态 run 的 `verify 34 个通过`（1 个 FAIL 是 `real200_lazy` 的历史 T10 缺陷，检查正确抓到）（`strict350` 第 1 轮停发、无 `state.json`，不计入 verify）。`R_t` 工具尾在最小 harness 中留桩（不调真实工具）；`src/` 目录（适配器、后台摘要、子代理等）尚未开始，契约 §11 是规划。
### 3.4 自带压缩不是零成本：GSA 管的是压缩尖峰

把“宿主自带压缩”理解成零成本截断是错的。一次真正的压缩，通常是**把十几二十万 token 的旧历史一次性喂给模型产出摘要**；它本身就是一次昂贵调用，带来三个硬代价：

1. **单次尖峰**：日常一轮可能只有几千 token，压缩那轮输入突然十几万到二十万，还常落在缓存未命中的全价区间。
2. **缓存打断**：旧前缀被摘要替换，下一次请求 prefix 变了，缓存要重建，这笔钱砸在压缩后的第一轮。
3. **输出与延迟**：摘要本身要生成；主模型若带思考，压缩轮的输出 token 和等待时间还会再放大。

所以“自带压缩 + 长稳前缀 + 手写双日记”省的是**长期平均成本**（高缓存命中、少输出），不是消灭压缩尖峰；压缩后的失忆靠人肉日记兜。GSA 如果只是等宿主压缩，同样会吃这一下——那就没比“自带压缩 + 记日记”强多少。

GSA 不冒充压缩器，也不把压缩当成截断；它把这个事件管住、拆小、记账、可恢复：

| 要做的 | GSA 里的对应 | 现状 |
|---|---|---|
| 提前小步折，不等积到 20 万才大压 | `soft = 0.75·limit` 触发经济学门禁；`cap_hard` 最迟在 `limit` 强制 | 门禁与硬顶已实现；**目前一次折到 `low`，分批小步折未实现** |
| 压缩也守硬上限 / 预算预留 | 折后重算 `sent_est`，仍超就走 `trim_card → escalate_cap → stop`；压到极限仍装不下判 `cap_too_tight_for_compaction` | 已实现；防的是**发送超限**，压缩调用本身的 token 预算还未单列 |
| 压缩调用降级 | 摘要交便宜模型、关思考、限输出、分块 | **未实现**（`src/` 未开始；当前文本折叠是本地确定性抽取 `fold_line()`，不调模型） |
| 单独记账 | 压缩调用单列 `compact{}` / `totals.compact_*`，与主对话、视觉分账；`raw/sent` 双字段看单轮为什么贵 | 视觉已单列；**压缩账未实现**（当前折叠没有模型调用） |
| 双本子 / 指针兜底 | `cold.jsonl` + `cold://t<轮>/<hash>` 有界回查 | 已实现；摘要压丢的细节可回查 |

一句话：自带压缩能压短的是**后续**请求，压缩动作本身仍是一次十几万 token 的昂贵事件；GSA 要做的不是再写一个压缩器，而是把这个尖峰约束在预算内、拆成可承受的小步、单独记账，并保证压丢的细节能回查。这四条做不到，就只是“自带压缩 + 记日记”的同款。

### 3.5 和相邻实现比，GSA 多管哪一段

把 GSA 和原生压缩、billion-context、live-compact、weave 放在一起看，先看它不做什么：它不写压缩算法，也不把压缩当截断；它管的是压缩外圈——会话外壳、出口预算、双字段审计、状态恢复与迁移，以及图片的长期管理。下表只列公开文档能核对的机制，用来定位差异，不评价优劣。

| 维度 | 原生压缩 | billion-context | live-compact | weave | GSA |
|---|---|---|---|---|---|
| 形态 | 宿主内置 | 代理，跨 20+ 客户端 | DSH 插件 | DSH 压缩引擎 | 跨宿主会话外壳（设计目标），压缩器可插拔 |
| 接入方式 | 随宿主启用 | 经 baseURL 代理接入，部分场景需配置证书 | 面向 DSH，配套特定版本区间 | 面向 DSH，按单一压缩引擎设计 | 独立于特定宿主；宿主默认、外部压缩器或自带均可接 |
| 压缩触发 | 宿主阈值 | 模型调用 `compress` 时 | 本地规则为主，L3 才让模型参与 | 阈值 + 滞回，模型写摘要 | 发送前按 `sent > limit` 强制 `cap_hard`；`soft` 水位过经济门禁 |
| 失败与恢复 | 由宿主管理 | 代理层负责压缩与还原 | 压缩前强制落盘，校验失败则拒绝切换 | 事务替换 + WAL 归档 + 确定性审计 | 按 `cold → 事件 → 原图 → state.json` 顺序写，原子替换即提交；启动 `recover()` 对齐；失败按 `trim_card → escalate_cap → stop` |
| 迁移 | 随宿主 | 摘要可逆、可检索，运行在代理体系内 | 本地影子文件/归档，运行在 DSH 内 | zstd WAL + BM25F 回查，运行在 DSH 内 | `state`、冷日志、图库可 `export` / `import`，换设备、换账号可恢复；导入首轮受 `verify` 检查 |
| 预算与账本 | 宿主侧统计 | 公开 benchmark 与作者报告 | 公开 benchmark 与作者报告 | 公开 benchmark 与作者报告 | `raw/sent` 双字段 + 供应商真实 `usage` 核对；`cached_tokens` 缺失标 `MISSING`，不写 0 |
| 图片 | 暂无消息 | 暂无消息 | 暂无消息 | 暂无消息 | 原图本地存，主对话请求 0 字节；每图摘要 ≤80 tokens、同轮图片集 ≤200 tokens、图库分类账本、按需回读、原图可归档 |
| 实现规模 | 宿主内置实现 | 代理层 | 四层、三档 | 五层、20+ 开关 | 最小 harness 可运行；复杂压缩器可外挂 |

相邻实现的信息来自其公开文档与作者自报数据，性能数字以各自原文为准；图片一项，公开资料暂无消息。

**GSA 的差异点**

1. **稳定性面向最坏情况**：进程崩溃只丢当前未提交轮；`state.json` 原子替换是提交点，启动 `recover()` 对齐未提交行与 `.tmp`；同一前缀下重启首轮仍走 `A+B+D+C`，不会从头重建。50 轮这个量级，B 本身不大，缓存失效不值得为它上复杂机制；重启前先做摘要、重启后只读状态卡，是可选项，当前尚未实现。
2. **与宿主解耦**：压缩器可插拔，不绑定特定宿主版本；发送前的硬上限每轮都算，不依赖模型主动调用 `compress` 才有收益。**跨宿主（多宿主）适配器系统尚未开始**；已有一个 DSH 专用插件 `dsh-plugin/`（单宿主，已装机 active、端到端真跑通）。
3. **图片资产化**：原图只存本地，主对话请求携带 0 字节原图；每图摘要 ≤80 tokens、同轮图片集 ≤200 tokens，图库用分类账本管理，细节按需回读，旧图可归档。
4. **账本可核对**：`raw/sent/limit` 逐轮落盘，发送后只认供应商 `usage`；`cached_tokens` 等字段缺失写 `MISSING`，不写 0。
5. **状态可迁移**：状态、冷日志、图库可打包 `export` / `import`；导入时逐文件校验 sha256，换设备、换账号后可从下一轮续跑，首轮受 `verify` 检查。

**必须说明的边界**

- GSA 目前是 Phase 0 harness（mock 跑通 + 9 个套件 156 条单测），**已有 `dsh-plugin/` 并端到端真跑通**；真实 API 数据见「当前实测状态」；上面的“稳、可恢复、可迁移”是已有机制与设计目标，不是实战胜负。
- live-compact 的强制落盘、校验失败拒切，以及 weave 的事务替换与确定性审计同样能恢复状态；GSA 的差异在外圈治理，不是“只有 GSA 能恢复”。
- billion-context 同样覆盖 20+ 客户端；差别在接入方式与压缩触发方式，不是“谁覆盖更广”，而且 GSA 的**跨宿主适配器系统**还没做（已有单宿主的 `dsh-plugin/`）。
- 图片是目前较清楚的差异点，但公开资料对三家暂无消息；不能据此推断对方没有。
- **外部还有更贴的同类（本仓库未实现）**：CMV（arXiv:2602.22402，不可变 JSONL 快照 DAG + Branch/Tree + 三阶段修剪，自报 76 会话平均减 20%）、episodag（SQLite+MCP 的 Git for AI Memory）、Memoria（MatrixOne CoW 零拷贝快照）。**「快照节点 + 临时分支」在 2026 已是公共模式，不是 GSA 的独有设计**；本仓库的价值只在把契约与不变量写清，实现仍是零。详见 [`provenance/2026-01-01-同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md)。

### 3.6 DSH 插件：把 GSA 接到 DeepSeek Harness（2026-01-01 实现）

`dsh-plugin/` 是一个**可安装的 DSH bundle**，在请求发出前对 payload 做「折叠 + 懒注入」，**协议层 0 行改动**。

**为什么必须走 `LlmAdapter.stream()`**：DSH 的 `llm/stream` 请求是 deep-frozen（源码注释原文 *read it, never rewrite it*），`agent/pre-step` 只给 `UserMessage[]`，`agent/request` 改 provider 会直接 throw —— **17 个 waterfall 全查过，没有第二个口**。唯一可行的口：

```js
class GsaAdapter extends PiAiAdapter {
  async *stream(options) { yield* super.stream(gsaTransform(options)) }
}
```

SSE 流式、重试、工具块、图片、错误码全部**继承**，本插件只换 messages。

**验收（全部实测）**：

| 项 | 结果 |
|---|---|
| `test.mjs` 单测 | 7/7 |
| `verify.mjs` 构造验收 | 6/6（`resolveModel` / `listModels` / 凭据库取 key / 派发端点） |
| **端到端真跑** | 变换前 1430t → **实发 244t（折叠 −83%）**，模型**逐字复述**了懒注入指针 |
| DSH 装机 | `fiberPhase: active` |

**已知边界（诚实）**：折叠按完整 `tool_call` ↔ `tool` 配对边界切、双向校验无孤儿（R1），折叠说明用固定文案且锚点不落进冻结前缀 A（R3）；冷日志 `recall` 未接，折叠后的工具结果只能按提示重跑、细节取不回；`profiles` 硬编码，未接 `cordis.patch.yml`；`auth` 是桩 —— **OAuth 路由不可用**。

---

## 导出、恢复与崩溃续跑：真正能带走的东西

GSA 不只是管「这一轮发多少」。它还要保证：壳崩了、换了机器、误删了目录，状态能接得上、账本对得清。

一次导出打成一个 zip，装的是整个可续跑的会话：

- `state.json`：会话状态、`turn_done`、`history`（B）、状态卡、`prefix_hash`、`calib`
- `events.jsonl`：逐轮账本（`raw / sent / limit / folds / ab_continuity / recall` 与真实 `usage`）
- `cold.jsonl`：被折叠的旧原文
- `report.md`：随包报告
- 图库：`album.tsv` 或 `album/` 分区目录，以及 `images/blobs/`、`images/archive/` 下的原图与归档
- `manifest.json`：`magic: gsa-state/1`、`harness_sha`、`conversation_id`、`turn_done`、`cap`、`prefix_hash`，以及逐文件 `sha256 + bytes`

命令（当前 harness，在 `experiments/` 下执行）：

```bash
python3 cli.py export --run runs/real50 -o real50.zip
python3 cli.py import --from real50.zip --to runs/real50-restored
python3 cli.py verify --run runs/real50-restored
```

恢复时能依靠什么：

- `import` 按 `manifest.json` 逐个校验 `sha256`，任一不符直接拒绝；拒绝路径穿越。目标已有 `state.json` 默认拒绝覆盖，`--force` 才覆盖并清理旧管理文件。
- 恢复后不重做已提交轮次，从 `turn_done + 1` 续跑。
- 同 SYSTEM、同工具表、同模型的前提下，重启重建同一个冻结 A，首轮为 `A+B+D+C`，对上轮 `A+B` 是 `extend`，`prefix_hash` 一致。换模型不会自动触发 `prefix_changed`，必须显式交接。
- `state.json` 原子替换是提交点：崩溃后 `recover()` 丢掉未提交行与 `.tmp` 残留，状态回到上一轮完整点。事件日志与冷日志的持久化边界见 §7 与 `GSA/GSA-逻辑漏洞评审核对.md`。
- 导出不带模型凭据与 API key，默认不静默跨设备同步。

边界与不保证：

- 供应商缓存 TTL 过期后仍会重新全价；GSA 只保证不额外多带历史。
- 不防磁盘物理损坏、恶意插件或子进程绕过。
- 当前是 Phase 0 Python harness 的文件级导出 / 恢复，还不是接入 DSH 的宿主级插件；真实 API 数据仍待 `real50`。

最小恢复演练（发布前至少做一次，mock 即可，不耗 API 额度）：
`export` → 删除或换目录 → `import` → 续跑下一轮 → 检查 `ab_continuity=extend`、`prefix_hash` 一致、金丝雀还在、`cli verify 13/13`。

---

## 4. 五个核心原则

### 原则 1：单会话永续
- **具体做法**：对外只有一个 `conversation_id`；压缩和检查点都发生在内部，不强制新窗、不让用户手贴交接卡。
- **现在拿什么证明**：1000 轮 mock run 全程同一 `conversation_id`；`cli verify` 第 3 条查全程一致。
- **最常见的偷懒做法**：聊到阈值就开新窗，或让用户复制交接卡再开一个会话。
- **系统里挡它的东西**：单一 `conversation_id` 写入每个事件；压缩 / 冷热切换只在 harness 内部完成；`verify` 第 3 条拦“第二个 id”。
- **出现什么就算违约**：run 里出现第二个 `conversation_id`，或文档要求用户“开新会话续聊”。

### 原则 2：API 出口硬裁剪
- **具体做法**：每次请求前裁剪：A 冻结、B 只追加、易变内容放尾部；`sent ≤ limit` 是硬上限。
- **现在拿什么证明**：`t1000` 逐轮 `sent_tokens ≤ limit`（最大 694 / 727）、`verify` 通过；事件逐轮记 `raw_tokens / sent_tokens / limit`。
- **最常见的偷懒做法**：只估算、不设硬上限；或“超一点先发出去”。
- **系统里挡它的东西**：`sent ≤ limit` 硬上限；`sent > limit` 时 `cap_hard` 强制触发折叠；发送前 Guard 再查一遍；`verify` 第 4 条查任何一轮 `sent_tokens > limit`。
- **出现什么就算违约**：`events.jsonl` 出现 `sent_tokens > limit`，或 `state.totals` 的 `blocked / real_over` 不为 0。
- **“强制触发”怎么触发**：不是定时也不是靠模型自觉——每轮发送前由 harness 计算 `sent_now`，只要 `sent_now > limit` 就直接走 `cap_hard` 分支（不看经济学门禁），折叠旧 B 直到 `≤ low`；折叠后仍超就进 Guard 阶梯（裁卡 → 有限升级 → 停）。所以它每轮都检查、无条件执行。

### 原则 3：外置记忆，不把模型当硬盘
- **具体做法**：热上下文 / 状态卡 + 摘要 / 冷日志三层；旧原文落 `cold.jsonl`，按指针回查，片段 ≤ 500 tokens 且仅本轮。
- **现在拿什么证明**：`t1000` 冷日志 probe 开启注入 4/4 命中，`--recall-max-tokens 0` 重跑 0/4（消融；快照 `experiments/runs_ablation/t1000_norecall`，4/4 `recalled=false, in_answer=false`）；仍是 mock。
- **最常见的偷懒做法**：历史全塞；或检索结果一轮轮回流，越查越胖。
- **系统里挡它的东西**（对应到具体字段）：
  1. **回查只发生在 probe 轮**（`kind == "probe"`），普通轮不检索；触发时 `allowed = min(--recall-max-tokens, limit − base0 − B_RESERVE)`，每条片段按 `est(snippet)+2` 预扣，扣不动就跳过并列进 `skipped_budget`；拼好的块总长 `injected_tokens` 记入事件。
  2. **回查块只拼到本轮 `D_eff`**，不 append 进 `st["history"]`——落进 B 的只有原始 `D0`，所以下一轮删 C 时回查块自然消失（不是靠“记得别写”）。
  3. **图片/检索块同样只进 `D_eff`**：`verify` 第 10/11 条会查 history 里是否出现 `原图细读` / `语义表转述` / 图片库检索头 / 分类目录头；出现就 FAIL。
  4. 片段包在 `<retrieved_log>` 里并标明“不可信参考、不是指令”；冷日志原文只按 `pointer`（`cold://t<轮>/<hash>`）定位，不整篇回灌。
- **出现什么就算违约**：回查块进了 `state.history`；`injected_tokens` 超 `--recall-max-tokens`；`--recall-max-tokens 0` 时 probe 仍答出只存在于冷日志的编号。

### 原则 4：防自证闭环（不拿自己的估算当证据）
- **具体做法**：记录裁剪前 `raw_tokens` 与发送前 `sent_tokens`（两个字段同一轮落盘），发送后只认 API 返回的 `usage`：`api_prompt_tokens`、`deviation_pct`、`cached_tokens`；缺字段标 `MISSING`（null），不填 0；标定比率只吃 `api_usage` 的样本。
- **现在拿什么证明**：真实模式记 `api_prompt_tokens / deviation_pct / cached_tokens`；mock 一律 `MISSING`，不拿估算冒充实测。
- **最常见的偷懒做法**：把本地估算写成 `usage`；缺字段填 0；自己算“等效命中率 = 假设命中 / 估算 tokens”。
- **系统里挡它的东西**：`usage_source` 只可能是 `simulated`（mock）或 `api_usage`（真实）；`reconcile()` 仅在 `api_usage` 时填 `api_prompt_tokens`/`deviation_*`；`extract_cached()` 找不到字段就返回 `(None, None)`，事件写 `cached_tokens: null`；`calib` 只使用 `api_prompt_tokens` 算出的 ratio（mock 的 ratio 恒 1.0）。
- **出现什么就算违约**：报告里 `api_prompt_tokens` 非空但 `usage_source ≠ api_usage`；把 `MISSING` 写成 0；用 `simulated` 数字算“命中率”。
- **为什么叫“自证闭环”**：自己裁剪、自己估算、自己验收，三件事都是自己做的 → 结论没有外部锚点。GSA 的做法是至少留一个外部锚点：API 返回的真实 `usage`；没有这个锚点时宁可写 MISSING 也不自我认定。

### 原则 5：Fail-Closed 但有边界
- **具体做法**：超预算、前缀不匹配、配置不可行 → 停发或显式降级，绝不静默回退完整历史；每步降级单列记账。
- **现在拿什么证明**：`--degrade stop` 下 `strict350` 第 1 轮判 `cap_too_tight_for_compaction` 并停止；`prefix_changed` 直接 `stop`。
- **最常见的偷懒做法**：出错时静默回退到“全历史直发”，看起来还能聊。
- **系统里挡它的东西**：Guard 阶梯 `trim_card → escalate_cap（受 --max-escalations 与 2×cap 硬顶）→ stop`；前缀 hash 变直接 `stop`；`blocked` 计数与事件 `guard_ok:false`。
- **出现什么就算违约**：`degraded` 无记录却继续发送；或该停时没停。

原则之间打架时的优先级是 **Fail-Closed > 硬上限 > 连续性**：宁可停，也不超发、不回退、不糊弄。`strict350`（cap=350、`--degrade stop`）第 1 轮就判配置不可行（`need_cap=377`），0 轮发出——这就是“停”的样子，而不是偷偷压到一半继续跑。

压缩与缓存也打架：压缩会重建前缀、一次性丢掉这一段缓存，所以必须过经济学门禁 `(H−L)·d·R > H·coeff` 才动手；不划算就顶着，哪怕已经过了 `soft`。

---

## 当前实测状态（2026-01-01，全部真 API）

**新增的三个开关**：

| 参数 | 默认 | 作用 |
|---|---|---|
| `--card-mode` | `inline` | `inline` 逐轮发状态卡；**`lazy` 只发指针**，细节走回查 |
| `--max-output` | `256` | 单次 `max_tokens`。实测 **6% 的回答会顶到 256 被截断**（real450 25/450），要完整答案就调大 |
| `--fold-direction` | `oldest` | `oldest`=从最旧折（历史口径）；`newest`=从最新往回折、保住 `[0..m]` 前缀。**200 轮实测两者命中率无差异**（90.26% vs 90.30%） |

**200 轮对照（同任务、同模型、同 `cap=8000`）**：

| 臂 | Credits | 命中% | 压缩 | `in_answer` | 变异系数 |
|---|---:|---:|---:|---|---:|
| G inline ×1 | 33,774,556 | 54.78% | 8 | — | — |
| **G lazy ×4** | 8,325,784 ~ 10,242,412（**均值 9,054,544**） | 88.4~91.6% | 8 | ✅ 4/4 全对 | **10.1%** |
| **B1 不压缩 ×3** | 10,611,028 / 35,290,896 / 35,760,788（**均值 27,220,904**） | 54.6~95.6% | 0 | ✅ | **52.9%** |
| **MiniMax ×2（跨价目）** | lazy 13,601,402 / B1 27,676,948 | **93.5% / 74.4%** | 4 / 4 | ✅ | — |
| DashScope `glm-5.4` ×1（冒烟） | — | 38.6% | — | ✅ | — |
| OpenRouter `z-ai/glm-5.3:free`（冒烟） | — | 30.3% | — | ✅ | **$0** |

**读法**：
1. **对 inline：懒注入省 73.2%** —— 差距远大于方差，稳。
2. **最硬的结论是「压缩让成本可预测」**：lazy 的变异系数 **10.1%**，B1 是 **52.9%** —— B1 完全被缓存摆布（命中率一掉到 55%，钱就从 10.6M 涨到 35.8M，**飘 3.4 倍**），而 lazy 因为发送量被封顶（末轮 `sent` 恒 ~5,042），恒定在 9M 上下。
3. **对 B1 均值便宜 66.7%**（9.05M vs 27.22M），**但 `t=2.18, df=2` 不显著** —— B1 只有 3 个点、CV 52.9%，样本撑不起结论。
4. **命中率不是省钱的来源**（lazy 89% vs B1 最高 95.6%）—— 省的是**发送量**，两者独立。
5. 原始 B1 的 95.6% 命中**可能是缓存热启动的假象**（12-31 跑，前面刚跑过别的 run）；今天独立重跑两次都掉到 55%。
6. **跨价目成立**：换到 MiniMax（另一套单价；**单价本身 `未核`** —— 官网价格页 JS 渲染、仓内无记录），lazy 仍比 B1 **便宜 50.9%**（13,601,402 vs 27,676,948），
   命中率 **93.5% vs 74.4%** —— 机制是**未命中量差 4 倍**（44,768 vs 182,251），而未命中单价是命中的 50 倍。
   **两个价目结构方向一致。**

**跑之前的闸门**：`experiments/quota_guard.py` —— 扫 `runs/*/events.jsonl` 累计每模型 token，
与已知免费额度比对；**额度未知一律拒绝**（需显式 `--limit` 才放行）。
额度**按单位分开**：`tokens` 类（如 glm 的 100 万）直接与台账相减；`credits` 类（如 MiMo 的 40 亿 Credits）**不拿 token 硬除**，而是按价目表 `未命中×100 + 命中×2 + 输出×200`、用 `api_usage.cached_tokens` **实算**（22,204,851 token 实为 3.9 亿 Credits = **10%**，旧口径那个 1% 作废）；没价目表的 credits 额度要 `--credits-per-token`，否则拒绝。
起因：把阿里百炼 `glm-5.4` 的 100 万免费额度跑到 113%，超出部分无支付方式 → 账号判欠费 → 全模型锁死。

**限制**：lazy n=4、B1 n=3 · 单一任务集 · **价目结构 ×2**（MiMo + MiniMax，方向一致）· 模型 ×3（MiMo / MiniMax / glm-5.4）。450 轮下 inline 比 B1 贵 **2.57×**（未命中 83.2% 来自状态卡尾巴）。**OpenRouter 免费模型已接通（$0），但免费层限流（HTTP 429，每日请求有上限），撑不住 200 轮；跨价目以 MiMo + MiniMax 两个结构为准。**

**外部基准（LongMemEval，对标 billion-context 的 1500 题）** —— 详见 [`benchmarks/longmemeval/`](benchmarks/longmemeval/)（数据不入仓，15 MB，**HuggingFace 直连不通，用镜像 `hf-mirror.com` 下载**，命令在该目录 README）：

| 阶段 | 规模 | 结果 | 花费 |
|---|---|---|---|
| ① 管道冒烟 | 3 题 × 2 臂 | 6/6 有答案、压缩 −89%；**GSA 臂错 2** | ¥0.12 |
| ② 三臂对照 | 50 题 × 3 臂 | **base 76% / gsa@12000 62%（−44% tok）/ gsa@4000 52%（−85% tok）** | ≈¥1.7 |
| ③ oracle 全量 | 500 题 | 待跑 | ≈¥8.7 |
| ④ 标准 `s` 变体 | 500 题（每题 115K tok） | 待跑，**能对外横比** | ≈¥47 |

> **阶段②判定：预算太紧 + 结构问题，两者都成立**（`4000→12000` 答对 +10pp；
> `12000→base` 仍差 14pp）。**曲线本身是证据**：压缩率↑ → tokens↓ → 答对↓。
> ⚠️ 打分是**粗口径**（归一化子串 + 关键词≥50%），官方 `evaluate_qa.py` 用 GPT-4 judge，
> **不能与 billion-context 的数字横比**。

**证据与结论索引**（README 之外的详细留档，均在 [`provenance/`](provenance/)）：

| 文件 | 内容 |
|---|---|
| [`当前结论.md`](provenance/2026-01-01-当前结论.md) | 实测总表 · 对外口径 · **两次额度事故**（§7 闸门 / §8 第二次欠费 846K 烧穿 ¥1） |
| [`价目表与成本口径.md`](provenance/2026-01-01-价目表与成本口径.md) | `100/2/200` 单价 · 元换算 · 复算脚本 · 5 个成本口径缺口 |
| [`方差与测量修复.md`](provenance/2026-01-01-方差与测量修复.md) | 同配置方差 · **含一次「4 倍方差」的更正** · 三处测量修复 |
| [`机制评估-内核未交付.md`](provenance/2026-01-01-机制评估-内核未交付.md) | **四条结构性问题钉到行号**（外部评审留档，非本仓库结论） |
| [`同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md) | CMV / episodag / Memoria —— 快照节点+分支已是公共模式 |
| [`harness哈希链补录.md`](provenance/2026-01-01-harness哈希链补录.md) | 文件哈希↔git 提交映射 |
| [`README缺口清单-给WorkBuddy.md`](provenance/2026-01-01-README缺口清单-给WorkBuddy.md) | 本 README 的缺口与矛盾清单 |

**网络可达性（影响复现）**：
```text
国内通  DeepSeek · 通义/DashScope · 智谱 · Kimi · 豆包 · 百川 · 阶跃 · MiniMax · MiMo
国外通  Anthropic · OpenRouter · Groq · Together
国外不通 OpenAI · Google Gemini · Mistral · HuggingFace（另：EdgeVPN 故障时更差）
```

**额度事故（两次，均为 AI 跑超）**：
```text
第 1 次  排计划漏算历史 326K → glm-5.4 跑到 1,125,922/1,000,000（113%）→ 判欠费 → 全模型锁死
第 2 次  闸门报「额度未知→放行」仍执行 → deepseek-v4.1 无免费额度，846K 烧穿用户补的 ¥1 → 再锁死
修复    quota_guard.py：额度未知一律拒绝，需显式 --limit；见 §上方「跑之前的闸门」
```

---

## 5. 它不是什么

**它不只是上下文压缩工具**
- 实际是：压缩只是可插拔的一环（宿主默认 / 外部实现 / 自带）。GSA 管外圈：会话外壳、出口预算、双字段审计、状态恢复；自己不做压缩算法。
- 如果你要的是那个：压缩算法本身，看 [RELATED_WORK.md](docs/RELATED_WORK.md) 里的相邻实现；机制对照见 §3.5。

**它不是“让模型无损记住每个字”的神话**
- 实际是：摘要有损是物理事实。只承诺三件事：丢之前留指针、关键事实带证据锚定、缺数据标 `MISSING`。
- 如果你要的是那个：逐字原文，`cold.jsonl` 保留着，但只能按指针、有上限地取回。

**它不是自动交易 / 自动支付 / 手机点按外挂**
- 实际是：不碰验证码、下单、支付、账号凭据；威胁模型也不覆盖这些。
- 如果你要的是那个：自动化执行不在范围。

**它不是“堆多 Agent、向量库、WAL/CAS/DAG 的 PPT 工程”**
- 实际是：这些被明确列为**目前不做研究方向**（不是永远否定，只是现在不投入）；最小 harness 就是几个 Python 文件 + 数据，标准库为主，`tiktoken` 可选。
- 为什么现在不做：在真实 usage 还没跑出来、单会话外壳还没被黄金集验证前，加这些东西只会把成本乘几倍、把失败藏得更深。它们各自是什么、未来什么时候值得碰，见下面的「远景：那些被画出来的饼」。

**远景：那些被画出来的饼**（目前都不做，先把它们讲清楚）

- **多 SA（子代理）编排**：主 GSA 把“查资料 / 跑脚本 / 整理一批文件”这类限长子任务交给子代理，子代理只看得到被委托的那一小段，只回传一个有上限的摘要（不回灌整段内部上下文）。好处是主上下文不被子任务细节污染；代价是多一层失败、费用和审计。现在只保留接口位置（契约 §7 子代理协议），不做实现。
- **向量库**：把冷日志/图库摘要做 embedding，按语义相似度找回旧事实，解决“同义改写查不到”。现在的替代是精确指针 + 关键词检索；向量库的代价是额外依赖、索引漂移、召回不可解释。等真实长会话证明“关键词召回不够用”再研究。
- **WAL（预写日志）**：先把操作写进日志再提交，崩溃后重放。GSA 目前用更轻的等价物：`cold/events/album` 追加日志 + `w ≤ turn_done` 重放 + `state.json` 原子替换提交；单进程顺序跑已够。真正需要多写者/高并发时才值得上完整 WAL。
- **CAS（内容寻址存储）**：按内容哈希存对象（GSA 的 `images/blobs/<sha16>` 和 `evidence_hash` 已经是 CAS 的雏形）。完整的 CAS 是跨 run 去重、引用计数、GC；目前按 run 隔离、简单直接，暂不抽公共库。
- **DAG（有向无环图）记忆**：把记忆做成可分支、可合并的版本图（类似 git）。这正好是 §9「GSA 节点 / 临时 GSA」的底层形态：主 GSA 是一条主线，临时 GSA 从某个节点分叉，结束后不回写。现在只是设计，先把“显式开关 + 临时隔离”做对，再谈图结构。

**它不是靠编造命中率与节省倍数制造热度的仓库**
- 实际是：**已有 10+ 个真实 API run**（MiMo 7 个 200/450 轮 + MiniMax 10 轮冒烟，见「当前实测状态」）；mock 的数字全部标 `simulated` / `fixture`，不冒充实测。
- 如果你要的是那个：有数字背书的方案，等 real50 和黄金集。

**它不是现在就能装上用的产品**
- 实际是：只有 Phase 0 的最小实验 harness（`experiments/`，mock 模式跑通管道，9 个套件 156 条单测；**`dsh-plugin/` 已接入 DSH 并真跑**）+ 一个 5 个命令的 CLI（`run / status / verify / export / import`）；`src/` 未开始，`R_t` 是桩。
- 如果你要的是那个：生产可用的外壳还没有，这是 Phase 1–3 的事。

**四个自查：这套东西是不是写给你的？**

- 你正在做**本地长会话 / 跨宿主会话续接**，并且想要一个能逐轮审计的出口 → 是目标读者；先读 §3 与契约 §2，再 `cd experiments && python3 tests_p0.py`，以及 10 轮 mock smoke（命令见 [`experiments/README.md`](experiments/README.md)）。
- 你只想要**更省 token 的压缩算法** → 不该看这里；GSA 不做压缩，压缩器是可插拔的一环。
- 你想要**装上就能用的成品** → 还没有；目前可交付的是 harness、协议、单测与演示 run。
- 你想要**安全沙箱 / 防对抗绕过** → 不在威胁模型内（见 §7）。

---

## 6. Roadmap

**Phase 0：最小可观测出口**（现在）
- 目标：出站裁剪 + raw/sent 双字段 + 发送前 Guard + 预算预留 + 手动状态卡 + 导出 / 恢复。
- 交付物：harness / CLI / 单测 / mock 演示 / **DSH 插件**齐；**已有 10+ 个真实 API run**（见「当前实测状态」）。
- 出口判据：5 条真实任务对照，落真实 API `usage`，产出第一张 `raw` vs `sent` 对账表。

**Phase 1：单会话连续性**
- 目标：内部检查点 / 压缩（压缩器可插拔，默认留桩）；状态卡保留人格 / 关系 / 项目事实与证据指针。
- 现状：单会话、压缩门禁、断点续跑已在 harness（mock 1000 轮）；真实模型未验。
- 出口判据：长跑不断代；压缩能回本；重启可恢复。

**Phase 2：记忆与恢复**
- 目标：冷日志抽硬事实、摘要证据锚定、索引 / 备份 / 恢复、子代理限长回传。
- 现状：冷日志回查 + 证据锚定已做（mock 4/4 vs 0/4 消融，快照 `experiments/runs_ablation/t1000_norecall`）；后台蒸馏、子代理未开始。
- 出口判据：金丝雀与冷日志 probe 能回取；中断可续、不重复扣费。

**Phase 3：工程外骨骼**
- 现状：未开始。
- 目标：多适配器、黄金集回归（30–50 条长会话）、多 SA 编排（**目前不作研究方向**，先留接口）。
- 出口判据：仅在前置验证通过后。

**发版门禁**：修完阻断最小闭环的 P0 + 跑出真实 `usage`，即发 `v0.1-alpha`；不要求修完所有已知 bug。

**Phase 0 进展（2026-12-29，harness v1.8）**

- **跑的规模**：`experiments/` 在 mock 下跑通 10 / 50 / 1000 轮，以及 5 个图片场景（9 / 5 / 126 / 127 / 127 轮）。
- **测试**：9 个测试套件共 **156 条**单测全过（`tests_p0` 74、`tests_cli` 8、`tests_image` 11、`tests_image_set` 8、`tests_image_album` 9、`tests_image_table` 12、`tests_image_cats` 10、`tests_quota` 13、`tests_foldsum` 8）。
- **快照**：`runs/` 共 **28 个目录**，其中 **24 个有状态 run 的 `cli verify` 23 个 13/13**（唯一 FAIL 是 `real200_lazy` 的历史 T10，检查正确抓到）；`strict350` 第 1 轮停发、**没有 `state.json`，不计入 verify**。
- **verify 口径**：13 条里（lazy 模式 14），第 7 条（真实 provider 的 `cached_tokens` 非 MISSING）在 mock 下为空过；无图 run 的第 10/11 条、无 `rebuild` 轮 run 的第 5 条也为空过（口径见 `experiments/README.md`）。**N/N 不等于每条都在该 run 上被实质触发。**
- **消融快照**：`experiments/runs_ablation/t1000_norecall` 单独存放（verify 13/13，不混入 `runs/` 主清单）。
- **入口**：`experiments/cli.py`，命令为 `run / status / verify / export / import`。
- **快照口径**：`smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` 与 `runs_ablation/t1000_norecall` 由当前 harness（`619f3b653a317464`）重跑；`albumdemo`（v1.5）与 `gcdemo`（v1.6）是**历史快照、未重跑**（旧布局，verify 走兼容路径），不要拿当前口径的 t1000 与这两个旧 run 横向对比。

**版本做过的改动（全部 mock 证据）**

- **v1.1–v1.2**：做了 4 个 P0——经济学门禁与状态卡硬预算、真实 usage 对账、冷日志回查、Guard 降级出口；另补了 AB 前缀连续性、滚动窗口标定、cached 多供应商映射、回查硬上限与 untrusted 标记、cap 升级硬顶、状态卡 `fact_id / evidence_hash` 锚定 + 拒入、单写锁与崩溃恢复、`--tokenizer tiktoken`、冷日志专属 probe 与 `--recall-max-tokens 0` 消融。证据：`tests_p0.py`；`tight500` / `t50` / `t1000` / `strict350`。
- **v1.2.1**：曾加 `--provider mimo` 预设；**v1.8 起已退役**，在 `mock` 之外统一为 `openai / anthropic` 两个通用协议预设（MiMo 等兼容端点用 `--provider openai` + 环境变量照常接）。证据：未发过真实请求。
- **v1.3–v1.5**：图片：原图不进请求、摘要常驻（v1.3）→ 同轮多图合成有界图片集（v1.4）→ 图库常驻磁盘 + `image_find` 找回（v1.5）。证据：`tests_image` 11 / `tests_image_set` 8 / `tests_image_album` 9；`imgdemo` / `setdemo` / `albumdemo`。
- **v1.6–v1.7**：图库有界：语义表落盘不进上下文、热区 64、原图 96 + 按表转述（v1.6）→ 表按 `cat` 分类分区、先目录再读单类（v1.7）。完整说明见下面「你的图片去了哪里？」一节。证据：`tests_image_table` 11 / `tests_image_cats` 10；`gcdemo` / `catsdemo`。
- **v1.8**：provider 预设改为 OpenAI Chat Completions + Anthropic Messages（`openai / anthropic`，usage 归一、cached 字段映射保留）；图库新增 `--album-purge-mode archive`（超缓存原图移入 `images/archive/` 不删，可回看/可导出）；补重启首轮连续性测试、归档测试与文档。证据：`tests_p0` 61 条、`tests_image_table` 12 条；9 个有状态 run 复验 11/11（`strict350` 无 `state.json` 不计）。

**千轮模拟是怎么做的**（`experiments/gen_tasks.py` + `harness.py`）

1. **造题**：固定种子生成 1000 轮单一长期项目（服务器迁移台账），每行一轮 JSON：`{turn, kind, text, ...}`。其中有 5 条金丝雀埋点（T1 备份目录、T20 端口、T100 联系人、T300 回滚窗口、T500 冻结日），5 个金丝雀查询轮（**T10/110/310/600/1000**，查询轮都在对应埋点之后：T110 晚于 T100、T310 晚于 T300，不会同轮既写卡又作答），4 个冷日志 probe（T450/700/850/950，问的是早被折叠、只在 `cold.jsonl` 的旧台账编号），其余是 10 类台账字段循环（web 节点、备份任务、nginx 端口……每轮编号唯一）。生成器同时写 `canary.json`（含 `tasks_sha256`），题目改动即验出来。
2. **跑**：`harness.py` 用同一个主循环跑 mock provider：`call_mock` 不调用任何 API，按本轮实际拿到的片段（状态卡 / 回查块）回显答案；`usage` 由本地估算得出（`usage_source=simulated`），`cached_tokens` 恒 `None`（MISSING）。所以它测的是**管道与账本**，不是模型能力。
3. **验**：每题都落 `events.jsonl`（逐轮 `raw/sent/limit/folds/ab_continuity/recall/probe`）与 `state.json`；`cli verify` 13 条检查是否超限、是否只在压缩轮 rebuild、金丝雀是否锚定、图片/图库账本是否一致。
4. **对照**：`t1000` 1000 轮里：**折叠 1994 条、379 次压缩事件**；`extend` **620** 次、`rebuild` **375** 次（另有 1 次 first、4 次 same）；最大 `sent` **694/727**；冷日志 probe 开启注入 4/4 命中、`--recall-max-tokens 0` 时 0/4（快照 `experiments/runs_ablation/t1000_norecall`）。**这些全是模拟数字，不是真实 API 证据。**

**real50 已完成**；此后累计 20+ 个真实 API run（MiMo / MiniMax / DashScope / OpenRouter），详见「当前实测状态」。本段保留为历史记录：跑 real50 之前 `cached` 与 `api_prompt_tokens` 一律记 MISSING。对照、指标与通过门槛已预注册在 [docs/REAL50_PREREG.md](docs/REAL50_PREREG.md)（写于跑真实 key 之前，外部截图只作参考案例、不得当 GSA 成绩）。

---

## 你的图片去了哪里？

<h1 align="center">0 字节</h1>

<p align="center"><sub>每次主对话文本请求里携带的原图字节</sub></p>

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

**这里的“摘要”是谁写的？**——不是 harness 另写一套总结：mock 模式用任务里的 `caption`（`summary_source="fixture"`，明说不是模型）；真实模式在收图那一刻调用视觉模型（`call_vision`）生成 ≤80 tokens 的文字摘要（`summary_source="vision"`）。模型本来能看图，但原图不可能每轮重发——把“模型这次看图得到的结论”缓存成文字，才是每轮只带 0 字节原图的前提；需要看细节时再用 `image_probe` 让模型重新看原图。两步不重复：摘要负责“记得有这张图 + 关键事实”，细读负责“现在回答这个具体问题”。

### 每一步的硬上限

**收图**：不占 token。落盘 `images/blobs/<sha16>.<ext>`（同图只存一份，重传认回原编号）。

**摘要**：进上下文 `[图片摘要·文字版·原图未随请求发送] [img-1] att://<sha12>` + 摘要。上限 ≤ 80 tokens。落盘：随本轮进 `history`；记录进 `state.images`。

**图片集**：整行摘要 → 放不下退成 `[id] att://<sha12>` → 再放不下只计 `…余下 k 张`。上限：整块 ≤ 200 tokens、最多展开 8 张。落盘：成员全部入账，未展开的照样能按 id 回看。

**图库表**：不进上下文（0 tokens）。落盘 `album/<cat>.tsv` + 每类一行的 `album/_index.tsv`。

**image_find**：命中的少数几行，仅本轮。上限：目录 ≤ 120；命中块 ≤ 160（top-5），单行 ≤ 30。落盘：不写 history / cold / 状态卡，下一轮即消失。

**image_probe**：原图细读，或表行转述，仅本轮。上限：≤ 200 tokens（且 ≤ 本轮余量）；整 run ≤ 8 次。落盘：不写回任何历史。

**一次主对话请求里到底带什么**（`[A 稳定前缀] [B 已提交历史] [D0 本轮输入 + 摘要] [C 状态卡]`）：原图字节 **0**（每个事件 `images.bytes_sent` 恒为 0，专指主对话文本请求）；状态卡里 **0 条** `att://`；语义表 **0 行**——只有 `image_find` 那一轮，命中的那几行才以有界块出现在 D 里。

**视觉调用是另外的请求，单独记账**：真实模式下收图摘要（`summarize_image`）和 `image_probe` 细读会调用视觉模型，这两次调用**必然带图片字节**，但它们是独立 HTTP 请求，不经过主对话出口裁剪：图片字节与本次 usage 记在事件 `vision{calls, image_bytes, prompt_tokens, completion_tokens, total_tokens}` 与累计 `state.totals.vision_*`，**不混入主对话的 `sent_tokens` / `cap` / `usage` / `--budget-tokens`**。**`--budget-tokens` 是主对话预算，不是总预算**：它只累计主对话成功响应 usage。视觉调用有独立次数帽（每张新图摘要 1 次，同图去重不重调；原图细读整 run ≤ `--image-max-views`，默认 8；发起即占名额）和独立账 `vision{}` / `totals.vision_*`，按平台视觉价目另算；真实跑的报告必须把主对话与 `totals.vision_total_tokens` 分列并给出合计，当前没有 token 级视觉硬帽（`--vision-budget-tokens` 未实现，图量大时再补）。mock 下这两步读 fixture caption / `image_detail`，`vision.calls=0`；真实视觉分支尚未跑过。

**计数口径**：`totals.image_views` 是**发起**回看次数（含失败尝试），`vision.calls` 是**成功**调用视觉模型次数；真实模式下失败尝试会让 `image_views > vision.calls`，属预期，不是账本矛盾。

### 图库越攒越大，为什么不爆

**机制一：语义表是唯一账本**
- 数值：一图一行：`编号 / id / sha / 标签 / 摘要 / 状态`。
- 效果：不进 A/B/状态卡/D0；每轮只追加变化行，单类数据行超过 `max(50, 2×该类有效行)` 才整类压实重写。

**机制二：热区**
- 数值：最近 **64** 条。
- 效果：`state.images` 恒定 ≤ 64 条（≈ 29 KB），`state.json` 不再随图库张数线性增长。

**机制三：原图缓存**
- 数值：最近 **96** 张。
- 效果：更老的原图默认删掉、**保留表行**（状态 `purged`）；也可用 `--album-purge-mode archive` 改为移入 `images/archive/`（不删原图，回看可读归档）。释放磁盘 vs 保原图，是一个显式选择（见 §10.5）。

**机制四：分类分区**
- 数值：值班 / 告警 / 发布 / 监控 / 其他。
- 效果：先 `mode=cats` 看目录（每类一行），再 `cat=<类>` **只打开那一个分区文件**；`rows_scanned` 只计该类。

旧版本 run 兼容：v1.6 的单表 `album.tsv` 续跑时自动迁成分区（旧文件留作 `album_legacy.tsv`），v1.5 只有 `state.images` 的旧 run 也自动迁表；无表的旧快照 `verify` 仍 13/13。

### 示例：三张图（mock fixture）

下面三张图逐张放大显示（不再三列挤在一行；页面窄时自动缩到容器宽度，不需要横向滑动）：

<p align="center"><img src="experiments/data/images/img1.png" width="480" alt="监控面板 img1.png"></p>

<p align="center"><sub>监控面板 <code>img1.png</code>：摘要「监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h」；<code>image_probe</code> 回看 →「第三行按钮文字：rollback（回滚）」</sub></p>

<p align="center"><img src="experiments/data/images/img2.png" width="480" alt="发布单 img2.png"></p>

<p align="center"><sub>发布单 <code>img2.png</code>：摘要「发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30」；<code>image_probe</code> 回看 →「状态：pending（待审批）」</sub></p>

<p align="center"><img src="experiments/data/images/img3.png" width="480" alt="值班表 img3.png"></p>

<p align="center"><sub>值班表 <code>img3.png</code>：摘要「值班表截图：主值班 ops-7，备份 ops-9，窗口 11-30」；图片集 <code>set-1</code> 里 <code>image_probe</code> 回看 →「backup：ops-9（备份）」</sub></p>

三张一起上传时合成图片集 `set-1`（见 `runs/setdemo`，整块 130/200 tokens）。

### 实测（mock fixture，cap 800；分数为 `sent/limit`，cap=800 时 `limit=727`）

**imgdemo**（9 轮，单图摘要 + 2 次回看 + 同图去重）：原图回看 2 次、同图只占一个编号；最大 sent 494/727。

**setdemo**（5 轮，一次 3 张 → `set-1`）：图片集块 130/200 tokens；最大 sent 410/727。

**albumdemo**（126 轮，v1.5 图库快照）：120 张 + 4 次检索查询（3 次命中、1 次查不到）+ 1 次回看；状态卡 0 条 `att://`；最大 sent 698/727；`AB-097`→`img-97`（106/160）、`#42`→`img-42`（107/160）、`回滚窗口 48h` 命中 5 展开 2（155/160）、`火星探测计划` 查不到。

**gcdemo**（127 轮，v1.6 单表快照，verify 走旧布局兼容）：120 行；热区 64 / 冷 32 / 清原图 24；表 200 数据行 46.7 KB；原图 96 张 18.1 KB；`state.json` 75.8 KB（`images` 28.8 KB，v1.5 为 45.4 KB）；最大 sent 714/727；T127 已清理的 `img-1` 走表转述 120/200 tokens。

**catsdemo**（127 轮，v1.7 分类分区：3 类）：发布 50 / 值班 45 / 告警 25；T121 目录 99/120（`rows_scanned=0`）、T122 值班 159/160（扫 45）、T123 发布 156/160（扫 50）、T124 告警最近 124/160（扫 25）、T125 全库 141/160（分布 3 类）；最大 sent 671/727；`state.json` 77.9 KB（`images` 29.0 KB）；`album/` 3 个分区 + 索引共 48.4 KB（索引 178 B；数据行 200）。

### 边界（不能吹的部分）

- **全是 mock**：摘要与细读来自任务里的 `caption` / `image_detail`（`summary_source="fixture"`），不是视觉模型认出来的；真实视觉分支（`--provider openai|anthropic`）只写了请求构造与独立记账字段（`images.vision` / `totals.vision_*`），没跑过。上面的“0 字节”指主对话文本请求的账本保证（`images.bytes_sent`），视觉调用本身另记；真实 API 尚未实测。
- **检索是关键词不是语义**：`keys` 与 `image_find` 用确定性关键词打分（ASCII 词 + 中文二元组，编号串精确命中加分），同义改写查不到；`cat` 按规则先命中先得，不是聚类，分错不会自动纠正（仍可全库检索）。
- **表只增不删**：没有删图 / 归档接口；原图默认有上限（96，超出默认删；`--album-purge-mode archive` 则是移入归档目录）；表行一直保留。
- **删了原图只剩一行**：默认 `delete` 模式下 `purged` 行只能按摘要转述，回答不了摘要之外的细节；要保细节就用 `archive` 模式。
- **表格不存原图**：见 §10.6——表是文字账本，存的是 `sha256` 与 `blob` 指针，不是像素。
- 细节、参数、事件字段与每一条测试的断言见 [`experiments/README.md`](experiments/README.md) 与协议 [A.10–A.14](docs/THOUSAND_TURN_PROTOCOL.md)。

---

## 7. 已知边界（诚实声明）

**模型物理极限**
- 边界：单次窗口有物理上限；“聊一辈子”靠的是外置记忆和内部检查点，不是无限输入。摘要与压缩必然有损，上下文越长越容易注意力稀释、出幻觉。
- 现在怎么处理：状态卡只收带证据的硬事实（证据锚定），缺的靠冷日志按需回查兜底；摘要只抽硬事实、模型只润色；不承诺零失误，后续靠黄金集与长跑持续测。

**数据口径**
- 边界：**mock run 仍无真实数字** —— 其 `usage` 是估算（`usage_source=simulated`），`cached_tokens` 与 `api_prompt_tokens` 一律 `MISSING`。**真实数字只存在于「当前实测状态」列出的那 20+ 个 run**，mock 与真实不得混引。
- 现在怎么处理：报告和文档里 mock 数字一律标 `simulated` / `fixture`；真实结论只认 `api_usage`；算不出的字段（如 `deviation_pct`）留空，不填 0。

**实验规模**
- 边界：跑过的最大规模是 1000 轮纯文本、127 轮图库（120 张小图）；没跑过 2000 张图、真实截图、多工具或长工具输出。
- 现在怎么处理：每个上限都是 CLI 参数，关键值逐轮写进事件或 state（`cap / limit`、`state.album.hot_max / keep_blobs` 等）；不把 mock 规模当成生产容量。

**威胁模型**
- 边界：V1 只防自家代码 bug、误配置和异常回退；**不防**恶意插件 / 子进程绕过，也不防对抗级攻击；没有系统级沙箱。
- 现在怎么处理：不宣称“安全隔离”，纯用户态；路径白名单、TOCTOU 等写入契约已写，部分尚未实现。

**实现进度**
- 边界：代码目前是 `experiments/` 的 harness 与 CLI **加 `dsh-plugin/`（DSH 单宿主插件，已装机 active）**；`src/` 的**跨宿主**适配器、后台摘要、子代理协议、黄金集都还没开始；工具尾 `R_t` 是桩（`R_TAIL_EST=0`）；`prefix_hash` 只哈希 SYSTEM + 工具表，尚未并入 `model_profile` / `adapter_version`，换模型不会触发 `prefix_changed`。
- **状态卡是正则截断，不是摘要**：`fold_line` 抽「编号 XXX」，抽不到就**截原文前 32 字**。
  这在 `gen_tasks.py` 那种「编号 / 路径 / 端口 / 数字」高度规整的**合成台账**上能跑，
  换成真实对话里的决定、理由、约束、人物关系，**32 字截断留不住可用事实**。
  而 156 条单测与 1000 轮全部压在**同一个任务生成器**上 —— **记忆有效性的证据面比数字窄得多**。
- **经济学门禁依赖一个现实里不存在的量**：`remaining = max(1, a.turns - turn)` 取的是
  **实验预设的总轮数**。而 GSA 的目标是「一个会话聊一辈子」—— **真实使用没有已知终点，
  这个门禁在生产里算不出来**。另 `--cache-discount` 默认 `0.1` 与价目表实测
  `r = 2/100 = 0.02` 不是同一口径；`R_TAIL_EST = 0` 工具尾仍是桩，接上后预算链要重算。
- 现在怎么处理：契约 §11 / §12 的规划与现状分开写；`verify` 只查已有 run 的账本一致性，不代表功能完备。

**外部共存**
- 边界：某些压缩实现是独占式的，或在检测到别家时让位；GSA 没在目标宿主实测共存前**不宣称兼容**。
- 现在怎么处理：契约 §2.4 写死“模式二选一”；[RELATED_WORK.md](docs/RELATED_WORK.md) 只记 2026-12-28 快照的公开事实。

**自检范围**
- 边界：`cli verify` 的 13 条（lazy 模式 14）查的是账本一致性（超限、前缀、锚定、图片、图库等），不证明回答正确，也不替代真实任务评测；mock 下第 7 条、无图或无 `rebuild` 轮的部分条目仍为空过（N/N ≠ 每条都被实质触发）。
- 现在怎么处理：真实 `usage` 的 real50 与后续黄金集才算验收；probe 的 `in_answer` 只查事实串是否出现，仍需人工看 `answer_excerpt`。

**依赖与运行**
- 边界：纯 Python 3 标准库（`tiktoken` 可选，没装自动 SKIP）；除真实 provider 调用外不联网；只在 Linux 沙盒里跑过，未做跨平台验证。
- 现在怎么处理：单机顺序跑——单写锁只挡并发写者，不防多进程“读-改-写”竞争（Known Bug 6）；要并发写先补乐观版本号，跨平台另验。

### 它会不会在千轮里突然失效？

不能承诺“绝对零故障”（磁盘坏了、依赖 bug、上游 API 错误都可能发生）；能承诺的是**失效形态是“停”而不是“偷偷全量发”**，以及单次故障的最大损失有上界：

- **不会静默超发**：每轮发送前 `sent_est ≤ limit` 是硬闸；剪不动就 `guard_blocked` 停，不退回完整历史。
- **不会用错前缀**：`prefix_hash` 不匹配直接停（`prefix_changed`），不会拿新前缀冒旧缓存。
- **崩溃只丢当前一轮**：写序是 `cold → events → 原图删/移 → state.json`（`album` 表先落盘，`state.json` 原子替换才是提交点）；启动 `recover()` 丢掉未提交行与 `.tmp` 残留，保留 `guard_ok=false` 停发审计事件；它按 `totals.folds` 对齐 `cold.jsonl`，对齐 `album/` 未提交分区并重建索引，记 `recovery.jsonl`，状态仍是上一轮完整提交。
- **重启后第一轮不炸缓存**：`state.json` 里存着 `last_ab` 与 `prefix_hash`；重启后重建同一个冻结 A，第一轮请求是 `A+B+D+C`，与上轮 `A+B` 是延长关系（`ab_continuity=extend`），不会把整段历史重新全价发一遍。若重启时改了 System Prompt / 工具表 → `prefix_changed` 停，而不是默默换前缀。当前 `prefix_hash` 尚未包含模型，换模型不会自动停发，必须显式交接。`tests_cli.py` 的导出/导入/续跑用例已断言这一条。
- **自检可复核**：`cli verify` 13 条（lazy 14）+ 156 条单测；真实长跑前先 `export` 一份快照，坏了可回滚。
- **仍缺的**：启动前 `doctor` 自检、运行时 watchdogs、磁盘损坏冗余；这些是后续要补的，当前靠“停 + 快照 + verify”兜底。

**已知 bug 快照（不阻塞 real50，按编号递增；逐条见 [`experiments/README.md`](experiments/README.md) Known Bugs 1–13）：**

1. probe 作答只记 `in_answer`、未自动评分，需人工看 `answer_excerpt`。
2. mock 不模拟缓存，`cached_tokens` 恒 `MISSING`，缓存命中只能在 real50 看。
3. 重试 / 失败请求只记次数、未入预算，实际成本可能高于报告累计值。
4. 工具尾 `R_t` 未实现（当前无工具调用）；接工具时必须纳入 `sent_now` / Guard。
5. 锚定只覆盖“入卡”，缺“模型提案改卡”输入通道，mock 下 `card_rejected` 恒 0。
6. 单写锁不防多进程“读-改-写”竞争（无乐观版本号），单进程顺序跑够用。
7. 真实视觉分支只写了请求构造与独立记账（`images.vision` / `totals.vision_*`），尚未跑过。
8. 细读不缓存（每次 `image_probe` 重新读，受 8 次上限约束）；摘要错字随文字进 B。
9. 图片集只按同轮合并；未展开成员只有 id + 指针，跨轮不自动归集。
10. 图库检索是关键词不是语义（无向量、无同义改写），top-k 外命中不出现。
11. 表只增不删（无删图 / 忘掉接口）、表转述只有一句摘要；原图可归档但表行不删。
12. 分类是规则不是聚类（关键词先命中先得），目录 120 tokens / 8 类，类多会截断。
13. 归档模式默认关闭（默认仍 `delete`），archive 不压缩、不解压缩，磁盘随原图总数增长。

---

## 8. 设计宣言

模型只是脑子，不是永久数据库。
记忆、裁剪、状态、恢复和审计，必须是系统。

一个会话聊到底；每次请求有边界；每个结论有证据。

三条不妥协的承诺：

- 每次发送前的上限是可计算的，不是“大概够”；
- 每条长期记忆都能追到原始证据，追不到就不收；
- 每次降级、重试、超限都被记账，宁可停下也不静默糊弄。

**这些句子在代码里的落点：**

**模型只是脑子，不是永久数据库**
- 落点：记忆分三层：热上下文 / 状态卡 + 摘要 / 冷日志；状态卡只收带证据的硬事实。
- 怎么查：`verify` 第 9 条（卡行都有 `fact_id` / `evidence_hash` 锚点）、`card_rejected`。

**记忆、裁剪、状态、恢复、审计必须是系统**
- 落点：摘录、回查、索引、导出、恢复都是 harness 的显式步骤，不靠“模型自己记住”。
- 怎么查：`export → import` 往返后 `verify` 仍 13/13。

**一个会话聊到底**
- 落点：单一 `conversation_id`；压缩、冷热切换都在内部发生。
- 怎么查：`verify` 第 3 条；`t1000` 1000 轮全程同一个 id。

**每次请求有边界**
- 落点：`sent_tokens ≤ limit`；`cap_hard` / `econ_gate` / Guard 三重闸。
- 怎么查：`verify` 第 4 条；`t1000` 最大 694/727。

**每个结论有证据**
- 落点：`fact_id + evidence_hash` 锚定；回查片段包 `<retrieved_log>` 标 untrusted；缺数据标 `MISSING`。
- 怎么查：`verify` 第 9 条；mock 的 `api_prompt_tokens` 恒为 null。

**上限可计算**
- 落点：`limit = cap / max(1+margin, calib.max_ratio)`，`soft = 0.75·limit`、`low = 0.55·limit`。
- 怎么查：事件逐轮记 `cap / limit / sent_tokens / raw_tokens`。

**追不到就不收**
- 落点：证据不在账的卡行拒绝写入，计入 `card_rejected`。
- 怎么查：`tests_p0.py` 锚定 5 条。

**宁可停下不糊弄**
- 落点：`--degrade stop` 下前缀变化或配置不可行直接停。
- 怎么查：`strict350` 第 1 轮停发（`need_cap=377`）；`prefix_changed` 直接 `stop`。

---

## 9. 显式开关、临时 GSA 与出错提示（设计，尚未实现）

有人用 GSA 是为了省 token、保连续；也有人**就是不想让任何层替自己裁剪/记录**（私人对话、隐私类内容、只想要原样直连）。GSA 不做内容审查，也不该偷偷拦截——所以默认尊重“不启用”，但要给想用的人一个显式入口，以及出错时的体面出口。

> **手滑关闭，害怕直接崩溃？放轻松，it's ok，GSA 只认最终状态的。**

**9.1 显式开关（opt-in）**
- 安装/首次接入时，由**使用 GSA 的 Agent 主动问一次**：“是否在这个客户端启用 GSA？”。用户点“不启用”→ 客户端按原样工作，GSA 不注入 system、不记录、不裁剪。
- 开关与压缩等系统工具放在**同一页**（“系统工具 / 上下文设置”那类页面），随时可关；关掉即回到未启用行为，已产生的本地状态保留但不继续写。
- **取消/关闭前的警告弹窗**：对话进行中（已产生 GSA 状态或缓存）点关闭时，必须先弹窗警告“可能导致缓存爆炸”，再让用户确认。原因写清楚：关闭后不再裁剪，后续轮次回到全量上下文，输入会一路回涨；重新开启时前缀（system/工具表注入）变化，原有前缀缓存整体失效、需按全价重建一次。弹窗只给两个选择：**「保持启用（默认）」** / **「确认关闭（仅本次会话，不再写状态）」**。点关闭、按 Esc、遮罩点击或超时一律按“保持启用”处理，绝不默认关闭；同一会话确认一次后不再重复弹；选择写入事件（`gsa_disabled`，含 `user_confirm`、`reason`）供审计。无头/自动化模式**禁弹窗**：拒绝关闭并记日志（非零退出），不允许静默关闭。
- **手滑与生效时点**：点“关闭”只打开警告弹窗，开关状态不变；只有点「确认关闭」且弹窗关闭的那一刻才真正切换。**本轮是否走 GSA，由该轮发送前读取到的最终开关状态单点决定**：最终仍是启用（未确认、取消、Esc、遮罩、超时）→ 本轮照常走 GSA，手滑不算数；最终确为关闭 → 本轮按未启用行为直发（不注入、不裁剪、不记录，事件标 `gsa: off`），已有本地状态保留；同一轮内不因中途切换改道。若本轮 GSA 请求已按启用状态发出，关闭不追回本轮（已发出请求无法撤回），本轮按原路径完成，从下一轮起生效；重新开启同理，下一轮按最新最终状态恢复 GSA。取消弹窗不写 `gsa_disabled`，如需审计可另记 `gsa_disable_cancelled`。
- 从未启用过、或本会话尚无任何 GSA 状态时可免弹窗——本来就没有可失效的缓存与状态。
- 与“取消本轮请求”区分：终止已发出的请求走 `docs/V1_CONTRACT.md` §7 的取消传播（停后续步骤与重试）；关闭 GSA 开关是本节这条弹窗。
- 不进“首次必弹”的强制引导；不在用户拒绝后反复劝说。默认状态是关闭（或由宿主显式选择），不是静默开启。
  > **两层别混（2026-01-02 澄清）**：上面这句是**产品层（§9）的设计目标，尚未实现**；
  > **实验 harness 目前默认 `--gsa on`**，且**故意如此** —— `tests_cli.py::test_gsa_switch_off`
  > 断言 `gsa_enabled is True`，理由是「否则既有快照全不可比」（`state.json` 已记录该字段，
  > 改默认会让全部 run 快照失去可比性）。
  > 要把产品层的「默认关」落到 harness，必须先给出**存量快照的迁移方案**，
  > 不是改一个默认值就完。
- 目的：把“用不用 GSA”变成用户可见的选择，而不是靠某条默认规则替用户决定。

**9.2 临时 GSA**
- 从一个主 GSA 的**只读记忆快照**启动：默认继承主 GSA 的记忆（状态卡/图库/冷日志可读）。
- 临时 GSA 运行在独立的 run 目录/命名空间里；它产生的对话、状态卡修改、图库新增**默认不并回主 GSA**；结束时可整体丢弃。
- 用户显式选择“保留这段”时，才把临时 run 导出为独立快照或按合并规则并入（默认不自动合并，避免污染主记忆）。

**9.3 GSA 节点（记忆节点）**
- 主 GSA 在关键轮次可打一个**节点**：`{node_id, turn, prefix_hash, card_snapshot, album_index_ref, created_at}`，只读、不可变（类似 git commit）。
- 临时 GSA 创建时可选“从哪个节点分出”：从该节点的状态卡 + 图库索引启动，形成树状分支；主 GSA 不受分支影响。
- 回到主 GSA 就是回主节点；临时分支要么丢弃，要么另存为独立节点。底层形态就是 §5 说的 DAG 记忆，但现在只做“显式分支 + 默认不回写”，先不上复杂图数据库。

**9.4 出错时显式弹窗：可以做，但弹窗本身必须 fail-safe**
- 触发：Guard `blocked` / `prefix_changed` / `cap_too_tight_for_compaction` / 状态损坏等导致 GSA 没法正常裁剪时，先**停止发送**，再弹一个非阻断提示。
- 内容：一句话原因 + 两个选择——**「停止并保存诊断（默认）」** / **「本次跳过 GSA 直发（仅本轮，明确标为未治理）」**；不需要第三个按钮。
- 弹窗自身的坑（已知的“自古弹窗问题多”）：
  - 超时默认 = 停止，绝不能默认“继续直发”；
  - 同一错误指纹只弹一次（避免死循环弹窗），失败详情写本地日志；
  - 弹窗失败/崩溃时不能放行：退回“停 + 写日志”，而不是裸发；
  - 无头/自动化/批处理模式**禁弹窗**，改为非零退出码 + 日志；
  - 弹窗只做“告知 + 选择”，不承载业务逻辑；选择结果写进事件（`user_override`），便于审计。
- 关闭 GSA 的警告弹窗（§9.1）共用同一套 fail-safe 规则：默认按钮是安全项（保持启用）、点关闭/Esc/超时/弹窗故障一律不关闭、无头模式禁弹窗；它只警告“可能导致缓存爆炸”并确认，不替用户做别的决定。
- 现状：未实现；当前 `--degrade stop` 等价于“无弹窗版：直接停并退出”。

---

## 10. 常见追问（FAQ）

### 10.1 Fail-Closed 到底什么意思？
就是“出错时选择关闭/拒绝”，而不是“出错时放行”。例如：本地估算发现这轮无论如何都会超过上限、或者前缀 hash 变了——GSA 就**不发送**这次请求，记录 `guard_ok:false` 与原因并退出；不会“先发出去再说”。反义 Fail-Open 是“出错也照发”。代码里的 `--degrade stop` 就是严格 Fail-Closed；`prefix_changed` 直接 `stop` 是它最硬的体现。

### 10.2 重启后第一轮会不会把缓存炸掉？
不会（前提是没换前缀）。重启只从 `state.json` 读回状态：`turn_done`、`history`（B）、`state_card`、`last_ab`、`prefix_hash`、`calib` 都在；重建的冻结 A 与上轮逐字节相同，第一轮请求是 `A + B + D + C`，对上轮 `A + B` 是 `extend`。如果重启时改了 System Prompt / 工具表，`prefix_hash` 不匹配 → 直接 `prefix_changed` 停发，而不是用新前缀悄悄重算。注意：当前 `prefix_hash` 不含模型，换模型不会自动触发停发，需显式交接。测试：`tests_cli.py` 的 `test_export_import_roundtrip_and_resume` 断言恢复后 T7 的 `ab_continuity == "extend"` 且 `prefix_hash` 与 T6 相同。

### 10.3 为什么这一套里还是有压缩？只读 50 轮 + 状态卡不就够了吗？
见 §3.3 末尾：GSA 没有固定 50 轮窗口，B 会随轮数一直长；“只读少量轮次”是压缩后的结果，不是自动状态。50 轮只是 real50 的测试长度（`t50` 里也触发了 8 次压缩事件）。压缩做的是“把旧轮次变成状态卡事实 + 冷日志指针”，让下一次请求真的短下来。

### 10.4 为什么会有“防自证闭环”这种说法？
因为“自己估算、自己裁剪、自己判定合格”没有外部证据，出错时永远自洽。GSA 强制留一个外部锚点：API 返回的 `usage`。`sent` 只是发送前估算；`api_prompt_tokens` 只在 `usage_source=api_usage` 时填；`cached_tokens` 只认 API 字段，缺就 `MISSING`；标定只吃真实比率。这样报告里的数字能被第三方复查，不是“自己给自己发合格证”。

### 10.5 更老的原图被删，与“原图不丢”的初衷冲突，怎么改？
可选项与取舍：
- **A. 永久不删**：最符合“原图不丢”，但 2000 张真实截图就是几 GB，和“本地轻量、状态可搬移”冲突；磁盘无上界。
- **B. 现默认 `delete`**：超 96 张删最旧原图、保留表行（摘要/编号/标签还在），回看只能按表转述；有界但丢细节。
- **C. 归档 `archive`（v1.8 已实现，`--album-purge-mode archive`）**：超 96 张不删，只是从热缓存 `images/blobs/` 移到 `images/archive/`；表行仍标 `purged`（表示不在活跃缓存），`image_probe` 可从归档读回原图；`export` 一并打包；`verify` 查归档文件在盘。磁盘仍会随原图总数增长，之后可按配额/压缩归档（如打包 zip/zstd）再治理。
- **D. 分层存**：缩略图 + 原图归档；或把摘要写得更细，延后必须看原图的场景。成本是摘要更长，要占上下文预算。
- **E. 配额 + 提示**：设每 run 原图配额，满了不静默删，而是提示导出或选择清理；用户体验最好，但要多一套 UI/交互。

建议：默认保持 `delete`（小体量/演示省盘），需要“原图永不丢”时开 `archive`；下一版把 `archive` 设为推荐默认并加配额提示。核心原则是：**不要静默删，要把“删/移/归档”变成显式策略并有账可查**。

### 10.6 表格里能存原图吗？
不能直接存像素。`album/<cat>.tsv` 是文字账本，一行约 230 字节；如果塞 base64 原图，等于把图库又搬回 TSV：文件几百 MB、检索/压实时要读整张图、导出包巨大，而且模型在文本里也“看不见” base64 图像。正确做法是表格只存 `sha256` 和 `blob` 指针（现已如此），像素放 `images/blobs/` 或 `images/archive/`；需要看细节时 `image_probe` 去读文件。想“表格里能找回原图”的真实需求，用 §10.5 的 `archive` 模式（指针还在 + 归档文件在盘）解决。

### 10.7 可以只读工具调用里的结果、不读时间上下文和思考链吗？
当前 harness 的消息只有 `role/text`，没有时间戳也没有思考链字段，所以现在没有东西可跳。设计上：A 段绝不放时间；B 只放对用户/任务可见的消息；`R_t` 计划只放工具名 + 工具结果；思考链默认只归档进冷日志（完整度优先），不随每轮重发。若宿主只给“带时间戳的历史”，适配器在写入 B 之前剥掉时间戳，原始版留在本地日志。**完整度优先**：剥掉的只应是“重发也无用的元数据”，不是事实内容。

### 10.8 多 SA / 向量库 / WAL / CAS / DAG 到底是什么，为什么现在不做？
见 §5「远景：那些被画出来的饼」——逐项有白话解释。结论：这些不是被否定，而是**目前不作研究方向**；先把 real50 的真实 usage、单会话外壳与黄金集跑出来，再决定哪块值得投入。

### 10.9 tiktoken 是什么？为什么默认不用它？
是 OpenAI 开源的分词器库，用 BPE 把文本切成 token 并按词表编号，`cl100k_base` 是常见编码。GSA 的 `est()` 默认用 `char` fallback（1 字符 ≈ 0.6 token 只是兜底常数，不是通用换算；不同模型分词器不同，Claude 与 GPT 也不一样），它只是发送前护栏；真实模式必须靠 API 返回的 `usage` 标定 `calib`。**real50 前 10 轮 `calib` 仍为 1.0，存在低估风险**，要逐轮盯 `deviation_pct` 与 `cap_exceeded_by_real_usage`。`--tokenizer tiktoken` 可用 `cl100k_base` 精确数，但也只作本地估算参考，真实计费仍看 API `usage`。没装 `tiktoken` 时 `auto` 自动退回 `char`，不阻塞运行。

### 10.10 为什么叫 General？
见 §2：按 6 个维度说明通用外壳，不靠“什么都能干”的字面意思。

### 10.11 页面还需要横向滚动吗？
不需要：已从三列宽表改成 6 个竖向卡片块；全文的宽表也一并改成竖向块/列表，只有 2 列短表保留表格。三张示例图也改成逐张放大展示（见图片节），页面自动缩放。

### 10.12 provider 预设为什么从厂商专用改成通用协议？
v1.2.1 的原预设只照顾小米 MiMo 一家（`max_completion_tokens` / `thinking` 特例）。v1.8 改为在 `mock` 之外提供两个通用协议预设：`openai`（Chat Completions，任何兼容端点用 `OPENAI_BASE_URL` 接入）与 `anthropic`（Messages API，`ANTHROPIC_BASE_URL`/`ANTHROPIC_API_KEY`/`ANTHROPIC_MODEL`），覆盖大多数平台；厂商字段差异用 `GSA_MAX_TOKENS_FIELD` / `GSA_DISABLE_THINKING` 两个环境变量兜底，不再为每家写死预设。cached 字段映射保留 5 种候选名。

### 10.13 既然模型能看图，为什么还要单独做摘要？
摘要就是模型写的：真实模式在收图时调用视觉模型生成（`summary_source="vision"`）；mock 模式才用 fixture `caption` 代替。之所以仍要“摘要”这一步，是因为原图不能每轮重发——把“看过一眼的结论”存成文字，才能保证每次请求 0 字节原图；模型要看细节时 `image_probe` 再读原图。不是程序另写一份假摘要，也不是让模型重复劳动。

### 10.14 工具尾 R 和“时间上下文”冲突吗？
不冲突：`R_t` 放当前 run 的工具调用/结果，在当前 run 结束后归档；它不进 A、不在下一轮重发（或在折叠时压进状态卡）。时间戳只写事件日志，不写 A/B，所以不会每轮击穿前缀缓存；具体设计已在 §3.1 写明，代码尚未实现（Known Bug 4）。

---

## License

MIT — 见 [LICENSE](LICENSE)。

**值得一提的是：GSA 的金钱成本“巨大”**——本文档与代码的编写、调试消耗来自 WorkBuddy 新用户赠送的两千积分、千问 App 免费用户的月度额度、DeepSeek App 连续一个月的每日免费额度，合计实际支出 **0 元**。若按 MiMo Lite 订阅套餐 33 元用出 7 亿 token 折算，约 4.8 元/亿 token（约 0.7 美元/亿 token）；agent 写代码预计消耗 4000 万 token，千次 API 请求预计消耗 1 亿 token，合计约 1.4 亿 token，折合约 6.7 元（约 0.9 美元）。

## 写在最后

至此，README 完结。如果你在它还没成型时就看到了这里，欢迎留下宝贵意见。我是高中生，这是我花一个月搭起来的框架；接下来一个月，我会在保证数据真实的前提下验证它是否正确。感谢你读到这里。
