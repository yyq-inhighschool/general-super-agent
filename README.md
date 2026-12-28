# general-super-agent
面向本地 Agent 的永续单会话控制层：一个对话聊到底，API 出口永远有界，外置记忆按需回查，缓存/状态/失败路径可审计。Design Manifesto / WIP，尚无实测指标。Persistent single-conversation control plane for local Agents: bounded API egress, external memory, cache-aware context pruning, auditable state &amp; recovery. WIP — no verified benchmarks yet.
# general-super-agent
## ⚠️ Known Bugs & WIP Disclaimer

**当前项目处于 Pre-MVP / WIP 阶段，存在已知 Bug 与未闭合边界，不应用于生产、实盘或无人值守长期运行。**

已确认/待修问题包括但不限于：

### 契约与架构层
- 消息顺序、工具循环与内部检查点边界仍有未完全锁死的时序场景；
- 压缩/检查点必然触发前缀缓存重建，重建成本与降级路径尚未实测；
- 摘要与状态卡存在信息损失；模型“自检”可能同源共谋，需确定性 `auditBlockOnLoss` 类红线校验；
- 检索结果防滚雪球、模型不调工具直接硬编路径等幻觉风险尚未完全封堵；
- Fail-Closed 目前只是插件/出口层合作式保护，不能防恶意插件/子进程绕过；
- 多文件原子替换、崩溃恢复扫描、WAL/事务化存档回查尚未完整落地；
- JIT 预热、路由锁窗、provider 窗口/缓存 TTL 表尚未实现；
- tokenizer 偏差、供应商 cached 字段差异、无缓存字段时的降级口径仍在验证。当前版本不等于完全版本，我将在修复已知bug之后再进行上架，该readme仅供您提出宝贵意见，不作实际生产参考，谢谢

### 实现与运行环境层
- 导出/导入、手动建库、旧版本兼容与恢复演练尚未完整自动化；
- 客户端/宿主崩溃、后台被杀、工作区迁移时仍可能依赖人工恢复；
- 路径白名单、TOCTOU、半写索引/坏 JSONL、孤儿临时文件等恢复边界未全量测试；
- 当前无经过审计的真实 API `usage` A/B 数据，不声明任何省 token、命中率或连续性指标。

### 处理原则
- 修不了的边界写入 `docs/KNOWN_BUGS.md` 与 Known Limitations，不假装不存在；
- 所有未验证数字标 `MISSING`，不编数据、不滑窗挑样本、不混模型口径；
- 优先修：缓存炸弹/裸发全历史、状态丢失、编造事实、恢复锁死四类 P0；
- 每个修复必须附最小复现与回归断言；未通过前不扩展多 SA/WAL/CAS/DAG。
> **让一个对话聊一辈子：不换窗、不丢连续感、API 出口永远有界、不炸缓存。**

面向本地 Agent 的**永续单会话控制层 / 上下文控制平面**。

对外，用户只面对一个持续会话；对内，每次发往 LLM API 的请求都经过硬裁剪、预算预留与可审计探针；记忆外置、冷热分层、按需回查，状态与日志可导出、可备份、可迁移。

![Status](https://img.shields.io/badge/status-design%20manifesto-orange)
![Stage](https://img.shields.io/badge/stage-pre--mvp-lightgrey)
![Claims](https://img.shields.io/badge/claims-none%20until%20verified-red)
![Scope](https://img.shields.io/badge/scope-local%20control%20plane-blue)

> **Status: Design Manifesto / WIP Placeholder.**
> 本仓库当前处于架构收敛与 MVP 前阶段，尚无可运行成品，也不声明任何性能、省钱、缓存命中或记忆准确率数字。
> 未来所有指标必须来自真实 API `usage`、原始日志与可复现脚本；不编数据、不滑窗挑样本、不混模型口径、不手改日志。

---

## 1. 为什么需要它

长对话 Agent 最终都会撞上四堵墙：

1. **上下文线性膨胀**：每轮重发历史，Token 成本与延迟一起上升。
2. **前缀缓存被动态内容击穿**：System Prompt 里改一个轮次/心情/时间戳，Prefix/KV Cache 全废，后端全价重算。
3. **记忆不是变脏就是变丢**：摘要丢关键路径/ID，检索结果滚成新的上下文垃圾；模型还会自信编造不存在的路径。
4. **为了不炸只能不停开新窗**：用户体验被切成碎片，“同一个它”消失，关系与项目连续性断裂。

`general-super-agent` 不追求“模型无限吞字数”，而是做一层控制平面：

> 对外，一个会话聊到底；
> 对内，每次请求有边界；
> 记忆外置、按需回查；
> 缓存、状态、失败路径全部可审计。

---

## 2. 为什么叫 General

它不是 DSHBox 的单点补丁，而是面向本地 Agent 的通用控制层：

- 可接不同 Harness / 客户端 / API 适配器；
- 不绑定单一模型、单一供应商；
- 状态卡、摘要索引、冷日志、探针日志可导出、可迁移、可恢复；
- 核心规则与具体应用解耦；
- 本地用户态优先，零额外系统权限优先。

---

## 3. 核心架构（一眼版）

```text
[A 稳定前缀]    System Prompt + 工具表（字节冻结，保护前缀缓存）
[B 已提交历史]  已完成轮次/run 的合法消息序列（只追加）
[D_N 当前输入]  当前用户输入
[C_N 当轮动态]  状态卡 / 摘要索引 / 检索片段（易变，放尾部）
[R_t 当前工具]  assistant(tool_call) ↔ tool(tool_result)（当前 run 内保留）
稳定前缀永远在前，易变内容永远在尾；
· 单轮出站 token 有硬上限；
· 超过阈值的旧原文不再发往 API，只留在本地冷日志；
· 工具循环结果在本次 run 内保留，避免多步失忆；run 结束再归档/压缩；
· 用户侧不换窗，内部可以检查点、压缩、冷热切换。
4. 五个核心原则

1. 单会话永续体验：对外同一个 conversation_id，不强制新开窗，不让用户手动贴交接卡。
2. API 出口硬裁剪：不靠无限大窗口硬扛；每次请求前裁剪，动态内容放尾部，稳定前缀字节冻结。
3. 外置记忆，不把模型当硬盘：热上下文、摘要状态卡、冷日志分层；按指针回查，不把几百万字全塞进每次请求。
4. 防自证闭环：裁剪前后双字段记录，与真实 API usage 对账；摘要优先脚本抽硬事实，便宜模型只润色；缺数据标 MISSING，不补数。
5. Fail-Closed 但有诚实边界：裁剪器失效、超预算、前缀不匹配就停发或降级，不静默回退完整历史；V1 防自家 bug，不吹防恶意绕过。
5. 它不是什么

· 不是“让模型无损记住每个字”的神话；
· 不是自动交易 / 自动支付 / 自动点按外挂；
· 不是堆多 Agent、向量库、WAL/CAS/DAG 的 PPT 工程；
· 不是靠编造命中率与节省倍数制造热度的仓库；
· 当前不是已实现产品，只是设计宣言与占位。
6. Roadmap

· Phase 0 — 最小可观测出口：出站裁剪 + raw/sent 双字段 + 发送前 Guard + 手动状态卡；5 条真实任务对照。
· Phase 1 — 单会话连续性：内部检查点/压缩，不强制换窗；状态卡保留人格/关系/项目事实与证据指针。
· Phase 2 — 记忆与恢复：冷日志抽硬事实、摘要证据锚定、索引/备份/恢复、子代理限长回传。
· Phase 3 — 工程外骨骼：多适配器、黄金集回归、多 SA 编排（仅在前置验证通过后）。

完整技术契约、消息生命周期、探针口径、Fail-Closed 与验收标准见：
👉 docs/V1_CONTRACT.md
7. 已知边界（诚实声明）

· 单次模型窗口仍有物理上限；“聊一辈子”靠外置记忆与内部检查点，不靠无限输入。
· 摘要与压缩必然有损；需要冷日志回查与证据锚定兜底。
· 上下文过长仍会导致注意力稀释与幻觉，必须持续测试，不承诺零失误。
· 数据缺失必须标 MISSING，不允许模型补数。
· 当前没有实测性能数字；README 只描述设计与目标。
8. 设计宣言

模型只是脑子，不是永久数据库。
记忆、裁剪、状态、恢复和审计，必须是系统。

一个会话聊到底；每次请求有边界；每个结论有证据。
License

待定 / 计划 MIT。

---

## 文件二：`docs/V1_CONTRACT.md`（复制到 `docs/` 目录）

```markdown
# V1_CONTRACT — general-super-agent 工程契约

> 本文是 V1 实现与验收的唯一工程口径。与 README 冲突时，以实现前最新修订的契约为准。
> 所有阈值均可配置；文中数值为默认/示例值，不是已验证结论。

---

## 1. 定位、威胁模型与权限边界

- 定位：本地/客户端的上下文控制平面，服务单一持续会话。
- 运行边界：优先纯用户态；不依赖 Root/Shizuku/无障碍/系统代理/支付账户。
- V1 威胁模型：
  - 防自家代码 bug、误配置、异常回退；
  - 不防恶意插件/子进程绕过、不防对抗级攻击；
  - 真正硬网关/网络权限层留后续，不夸大。
- 数据纪律：
  - 不手改日志、不混模型口径、不滑窗挑样本；
  - 所有性能/成本/命中率结论必须附真实 API `usage` 与复现脚本；
  - 缺失标 `MISSING`，禁止模型补数。

---

## 2. 请求布局与缓存时序

### 2.1 出站顺序
```text
[A Canonical Stable Prefix]
  System Prompt + Canonical Tool Schema + prefix_manifest_hash

[B Committed Append-only History]
  只含已完成 run 的合法消息序列

[D_N Current User Input]

[C_N Turn Context / State Card / Retrieved Tail]
  turn-ephemeral，易变，放尾部

[R_t Active Run Tool Tail]
  assistant(tool_call) ↔ tool(tool_result)
  run-ephemeral，当前 run 内保留
  2.2 不变量

· A 段字节冻结：工具按 name 排序；canonical JSON（键排序、无多余空白、UTF-8 NFC、固定数字/换行）；禁止写入时间戳、轮数、心情、版本号等动态内容。
· prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version)。
· System Prompt/模型/适配器变化 → 新前缀键，不混用旧缓存。
· C_N 必须放 D_N 之后：下一轮删除 C_N 时，A+B+D_N 仍连续可缓存。
· R_t 工具调用与结果必须成对、只追加、保持时序，不能插回 D_N 之前。
· 客户端看不到供应商隐藏前缀；rawPromptTokens 仅统计客户端可见部分。
· 缓存有效边界只诚实声明到 D_N（及 A/B 已追加部分），不吹全序列命中。

2.3 生命周期与归档

· turn-ephemeral (C_N)：仅当轮生成有效，不写回 B；同 run 内冻结，不随工具步刷新。
· run-ephemeral (R_t)：多步工具循环内保留，避免失忆；run 结束或 compact 后压缩归档。
· 轮结束：
  · 不压缩：D_N + R_t 原样 append-only 进 B；
  · 压缩/Compact：允许一次明确前缀重建，结果压成状态卡/摘要进 B，重建成本单独记账。
· 压缩触发统一规则：
  ```text
  should_compact =
    (window_usage >= soft_threshold_pct)
    OR (remaining_budget < reserved_output + reserved_tool_estimate)
  ```
  取消“每 30 轮定时自动压前缀”。
  3. 单会话连续性、模型绑定与迁移

· 对外保持单一 conversation_id，不强制新开窗。
· 内部允许检查点、压缩、冷热切换，用户感知不断代。
· 会话绑定单一主模型：禁止两个模型同时读写同一主上下文。
· 换模型/换端必须显式交接：
  · 冻结旧状态；
  · 生成模型无关的状态卡 + 冷日志指针；
  · 新 run 绑定新模型；
  · 跨设备只能离线导出/导入，默认不静默同步。
· 上下文边界：一份上下文 = 一个设备 + 一个客户端 + 一个会话 + 一个当前主模型。
4. 记忆分层、索引与安全

4.1 L1 热上下文

· 稳定前缀 + 最近窗口 + 状态卡 + 当前输入 + 当前 run 工具轨迹。
· 窗口按 token/字节预算优先（参考最近 10~20 轮，硬上限 50 轮可配置）。
· 单次工具输出硬截断（示例 2k~4k tokens）；大输出只留截断 + 指针 + hash。

4.2 L2 摘要/状态卡

· 后台异步、便宜模型生成，默认关思考。
· 必保留：轮次/时间范围、已确认事实、未决问题/阻塞、关键变量/路径/命令/返回码/ID/报错串、冷日志指针、归档范围声明。
· 单份预算示例 3k~8k，硬上限 10k；超预算删除优先级：
  未决阻塞 > 关键路径与 ID > 最近变更 > 过程叙述。
· 逐条证据锚定：fact_id + evidence_pointer + evidence_hash + version/time + confidence。
· 模型只润色，不得改关键数值/路径/ID；无法在原始日志锚定的事实拒绝入索引。
· 摘要自检门禁：生成时输出路径/命令/ID 清单，缺项拒绝写入；每 10 次抽 1 次双模型 diff，异常入日志。

4.3 L3 冷日志与 GC

· append-only 原始归档，默认不注入，按 raw_pointer 回查。
· 可审计分层归档：热分片完整，冷分片可压缩/合并但保留 manifest/hash/事实锚点。
· GC 按引用计数/TTL/分片轮转；指针失效返回 POINTER_EXPIRED，降级事实锚点。
· 索引：分片存储、只加载最近 N 条、原子写（临时文件 + rename）、禁止未验证脏数据入索引。
4.4 路径与 TOCTOU

· raw_pointer/artifact_pointer 白名单限制在 memory/ 下，realpath/resolve 校验防 ../ 与 symlink 穿越。
· 防 TOCTOU：打开文件句柄后校验 hash/快照读。
· 外部网页/工具内容标 untrusted；V1 尽量只做 schema 白名单结构化抽取，原文不进主控；不吹标签即隔离。

---

5. 检索防滚雪球与防自信幻觉

· 检索结果默认 ephemeral，不写回 B，下一轮丢弃。
· 固化条件：模型输出明确引用摘要实体（路径/ID/数字/报错串/[ref: sum_x]），且本轮检索/冷日志唯一命中、来源 hash 校验通过，才把指针固化进状态卡。
· 未引用或校验不过：拒绝固化，宁可下轮重查。
· 状态卡必须携带已归档范围声明（哪些轮次/文件已归档、需先调 time_context、不得凭记忆编造）。
· 防幻觉测试：询问归档事实时，看是否先调工具而非硬编。
6. 冷启动离线蒸馏（交接）

· 流程：
  1. 确定性脚本抽硬事实（正则/JSON/返回码/路径存在性/时间戳/tool_call_id/文件变更/报错串）；
  2. 便宜模型关思考分块 map-reduce 润色叙事；
  3. 生成状态卡 + 索引；
  4. 失败/超时/无法锚定 → 降级“硬事实清单 + raw_pointer”，不瞎编。
· 单次硬上限：最大读取字节/块数/输出 token/超时。
· 增量蒸馏：只处理上次 checkpoint 后新增日志；旧日志归档不动。
· run-ephemeral 工具结果进 L2：只抽状态变化/关键返回码/路径/ID/冷指针；原始大输出不喂润色模型。
· 优先级：冷日志离线蒸馏 > 旧缓存热时尾部追加触发；最坏接受一次重建，绝不反复。

---

7. 子代理协议与熔断

· 只回：status + result_summary(≤2000 tokens) + raw_log_pointer。
· 失败附：error_code + last_error_summary(≤300 tokens) + evidence_pointer。
· max_tokens_per_task 分级：light=4000 / standard=20000 / heavy=全局预算审批硬顶，与 result_summary≤2000 分开。
· artifact 二次拉取：expand_artifact(pointer, section, limit)，max_expand_calls=2，单次限额 2000，计入总预算。
· 熔断：max_steps、timeout、总 token 上限；失败只回状态与指针。
· 取消传播：主控超时/中断级联 cancel token，停后续步骤与重试；承认已发出的单次 LLM 请求无法撤回，不吹取消即停计费。
· 禁止原始刷屏日志回灌主上下文。
8. 双字段探针、预算与账本

· 探针位置：adapter/出口组装最终 payload 处。
· 裁剪前 rawPromptTokens（含工具 schema/隐藏前缀估算）；裁剪后 sentPromptTokens。
· 按 request 记录、按 turn 汇总；重试/流式中断单列。
· 对账主口径：真实 API usage；本地 tokenizer 偏差只作异常提示，不设死 5% 误报。
· 显式映射 cached 字段（OpenAI cached_tokens、Anthropic cache read/creation 等）；无字段只报裁剪量，不冒充命中率。
· 发送前预算预留：输入 + 最大输出 + 工具预估 + 子代理预算，先扣账本再发。
· 探针日志脱敏，不记密钥/PII，设保留期。

---

9. 验收、黄金集与基线

· 黄金集 30~50 条长会话任务，标注关键实体/路径/决策/未决项；定位回归守门，不作统计显著性结论。
· 固定条件：模型版本、温度、工具 mock/网络延迟、缓存冷热、A/B 交叉顺序。
· 确定性硬门禁：
  · sentPromptTokens 超 cap 通过率 100%；
  · 归档实体回取率 ≥95%（明确分母与版本覆盖）；
  · 成本/重复工具调用不退化超守门线；
  · 摘要自检通过率与抽样 diff 异常率。
· 必看任务指标：任务成功率、答案正确率、人工接管率、误降级率、重复工具调用次数、P50/P95 延迟、每百轮成本。
· 基线：全历史单会话 / 固定滑动窗口 / 简单滚动摘要 / 无状态卡纯 RAG / 本方案。
· 公开 benchmark 仅参考；私有长会话以自建复现实验为主。
· 成本明细含主链、子代理、后台摘要、冷蒸馏、重试；压缩重建单独记账。
10. Fail-Closed、恢复与单写队列

· 发送前 Guard：
  sentPromptTokens <= hardCap、前缀 manifest 匹配、状态卡/归档声明版本合法、工具输出已截断、crop_active=true、预算预留通过。
  任一失败本地拦截。
· 异常降级：停本轮、保留冷日志、用状态卡/冷蒸馏开小上下文或只读降级；绝不静默回退完整历史。
· 重启自检：manifest/CRC/SHA256 校验；坏 JSONL/半写摘要/孤儿 temp 隔离到 quarantine/；后台重建索引 + 只读兜底。
· 只读安全模式恢复出口：rebuild index / export state / start new run。
· 单写队列：
  · P0 前台（用户输入/工具循环/状态卡临界写/Guard）不可被后台阻塞；
  · P1 后台（摘要/冷蒸馏/索引重建）低优、可中断、可降级；
  · 队列满丢/延后 P1，绝不阻塞 P0。
· 崩溃原子性：每文件临时文件 + fsync + rename；大文件分段 + manifest 版本；启动恢复扫描 + 幂等键。
· cp.active 由启动自检 + 每请求 Guard 维护；未 true 禁止自动任务，只允许手动小会话/只读降级。
11. 目录结构（规划）

```text
general-super-agent/
├── docs/
│   └── V1_CONTRACT.md
├── src/
│   ├── adapters/
│   ├── core/
│   ├── memory/
│   └── probes/
├── scripts/
├── tests/
├── runtime/
│   ├── memory/
│   ├── logs/
│   ├── artifacts/
│   ├── quarantine/
│   └── tmp/
├── config/
│   ├── config.example.json
│   └── .env.example
├── .gitignore
└── README.md
```

· runtime/、真实 .env、原始日志、大 artifact 不进 Git，必须备份。

---

12. V1 实施顺序与明确不做

Phase 0（先做）

1. 独立目录 + 备份/导出/校验脚本；
2. 出口裁剪 + raw/sent 双字段 + 发送前 Guard + 预算预留；
3. 手动 /super 或状态卡 + /compact；
4. 5 条真实任务对照，落真实 API usage。

Phase 1–2

· 冷日志抽硬事实、摘要证据锚定、索引/恢复、子代理限长与熔断。

Phase 3+

· 多适配器、黄金集回归、多 SA 编排（仅在前置验证通过后）。

V1 明确不做

· 多 SA DAG、WAL/CAS、Capability 沙箱、审批链、重型向量库；
· 自动支付/验证码/自动下单；
---

## 写在最后 / Call for Feedback

当前版本不等于完整版。我会先修复会阻断最小闭环的 P0 缺陷，并跑出真实 API `usage` 与导出/恢复验证后，再发布 v0.1-alpha；在此之前本 README 仅供技术评审与收集意见，不作生产、实盘或无人值守参考。

如果你在项目尚未成型时看到这里，欢迎只提**具体、可复现的技术意见**（消息时序、缓存边界、恢复路径、安全边界、接口契约）。我是一名高中生，这个框架花了一个月收敛；接下来一个月重点是在保证数据真实的前提下做实测验证。感谢看到这里。
