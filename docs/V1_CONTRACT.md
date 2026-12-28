# V1_CONTRACT — general-super-agent 工程契约

> 本文是 V1 实现与验收的唯一工程口径。与 README 冲突时，以实现前最新修订的契约为准。
> 所有阈值均可配置；文中数值为默认/示例值，不是已验证结论。

---

## 1. 定位、威胁模型与权限边界

- 定位：本地/客户端的会话外壳与出口治理层，服务单一持续会话；不实现压缩算法（见 1.1）。
- 运行边界：优先纯用户态；不依赖 Root/Shizuku/无障碍/系统代理/支付账户。
- V1 威胁模型：
  - 防自家代码 bug、误配置、异常回退；
  - 不防恶意插件/子进程绕过、不防对抗级攻击；
  - 真正硬网关/网络权限层留后续，不夸大。
- 数据纪律：
  - 不手改日志、不混模型口径、不滑窗挑样本；
  - 所有性能/成本/命中率结论必须附真实 API `usage` 与复现脚本；
  - 缺失标 `MISSING`，禁止模型补数。

### 1.1 Non-goals（V1 明确不做）

- **不实现压缩算法**，不自建 compaction 引擎，不替换宿主的 `compaction-basic`；
- 不替代 billion-context / dsh-live-compact / dsh-compaction-weave 的历史压缩与摘要能力；
- 不把"防恶意绕过"算进威胁模型（见上文 V1 威胁模型）；
- 不做多 SA DAG、WAL/CAS 框架、Capability 沙箱、审批链、重型向量库。

相邻项目对照、已覆盖卖点与共存规则见 [RELATED_WORK.md](RELATED_WORK.md)。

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
```

### 2.2 不变量

- A 段字节冻结：工具按 name 排序；canonical JSON（键排序、无多余空白、UTF-8 NFC、固定数字/换行）；禁止写入时间戳、轮数、心情、版本号等动态内容。
- prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version)。
- System Prompt/模型/适配器变化 → 新前缀键，不混用旧缓存。
- C_N 必须放 D_N 之后：下一轮删除 C_N 时，A+B+D_N 仍连续可缓存。
- R_t 工具调用与结果必须成对、只追加、保持时序，不能插回 D_N 之前。
- 客户端看不到供应商隐藏前缀；rawPromptTokens 仅统计客户端可见部分。
- 缓存有效边界只诚实声明到 D_N（及 A/B 已追加部分），不吹全序列命中。

### 2.3 生命周期与归档

- turn-ephemeral (C_N)：仅当轮生成有效，不写回 B；同 run 内冻结，不随工具步刷新。
- run-ephemeral (R_t)：多步工具循环内保留，避免失忆；run 结束或 compact 后压缩归档。
- 轮结束：
  - 不压缩：D_N + R_t 原样 append-only 进 B；
  - 压缩/Compact：允许一次明确前缀重建，结果压成状态卡/摘要进 B，重建成本单独记账。
- 压缩触发统一规则：
  ```text
  should_compact =
    [(window_usage >= soft_threshold_pct)
     OR (remaining_budget < reserved_output + reserved_tool_estimate)]
    AND [(H - L) * cache_discount * R_remaining > H * rebuild_coeff]
  ```
  - 前半是"窗口满不满"；后半是**经济学门禁**（借鉴 live-compact 的 λ 判据）：`H` 触发时占用、`L` 压后占用、`cache_discount` 缓存输入价/输入价（默认 0.1）、`R_remaining` 预计到下次重建的轮数（用最近 50 轮均值估）、`rebuild_coeff` 1.2–1.5。
  - 不满足经济学门禁时不压，哪怕窗口已过阈值；回本条件近似 `10H/(H−L)` 轮。
  - 取消"每 30 轮定时自动压前缀"。

- 压缩的原子单位与执行者：
  - **落刀位置**：最小单位是「完整 tool-use 对 / 一个阶段」，禁止把一次工具循环切成半截；单条超大工具输出用「头尾存根 + 指针」单独处理（不参与摘要）。
  - **执行者**：默认确定性抽取优先、便宜模型只润色；主模型自压（billion-context 路线）是可选模式，不是默认。
  - **提交**：摘要 + 归档范围声明 + 指针 + 哈希作为**一个事件**提交，Guard 通过后才写入 `B`；重建成本单独记账。

### 2.4 与既有压缩生态的边界（共存 / 互斥）

- GSA 不碰会话历史压缩器，不替换宿主 `compaction-basic`；出口裁剪只影响本次发送视图（`C_N` / `R_t` 等 turn/run-ephemeral 内容），不改写 `B` 段已提交历史。
- 共存分工：对方负责历史压缩，GSA 负责会话外壳 / 预算 / 双字段审计 / 状态导出恢复。
- 互斥事实：weave 独占禁混用；live-compact 检测到 `penro-loop` / `billion-context` / `dsh-lcm` / `weave` 会自动让位。若 GSA 在出口改 payload 被识别为压缩代理而触发让位，则按"模式二选一"处理，不宣称兼容。
- 未在目标宿主实测共存前，README 与 release note 不得写"兼容 X"。

## 3. 单会话连续性、模型绑定与迁移

- 对外保持单一 conversation_id，不强制新开窗。
- 内部允许检查点、压缩、冷热切换，用户感知不断代。
- 会话绑定单一主模型：禁止两个模型同时读写同一主上下文。
- 换模型/换端必须显式交接：
  - 冻结旧状态；
  - 生成模型无关的状态卡 + 冷日志指针；
  - 新 run 绑定新模型；
  - 跨设备只能离线导出/导入，默认不静默同步。
- 上下文边界：一份上下文 = 一个设备 + 一个客户端 + 一个会话 + 一个当前主模型。

## 4. 记忆分层、索引与安全

### 4.1 L1 热上下文

- 稳定前缀 + 最近窗口 + 状态卡 + 当前输入 + 当前 run 工具轨迹。
- 窗口按 token/字节预算优先（参考最近 10~20 轮，硬上限 50 轮可配置）。
- 单次工具输出硬截断（示例 2k~4k tokens）；大输出只留截断 + 指针 + hash。

### 4.2 L2 摘要/状态卡

- 后台异步、便宜模型生成，默认关思考。
- 必保留：轮次/时间范围、已确认事实、未决问题/阻塞、关键变量/路径/命令/返回码/ID/报错串、冷日志指针、归档范围声明。
- 单份预算示例 3k~8k，硬上限 10k；超预算删除优先级：
  未决阻塞 > 关键路径与 ID > 最近变更 > 过程叙述。
- 逐条证据锚定：fact_id + evidence_pointer + evidence_hash + version/time + confidence。
- 模型只润色，不得改关键数值/路径/ID；无法在原始日志锚定的事实拒绝入索引。
- 摘要自检门禁：生成时输出路径/命令/ID 清单，缺项拒绝写入；每 10 次抽 1 次双模型 diff，异常入日志。

### 4.3 L3 冷日志与 GC

- append-only 原始归档，默认不注入，按 raw_pointer 回查。
- 可审计分层归档：热分片完整，冷分片可压缩/合并但保留 manifest/hash/事实锚点。
- GC 按引用计数/TTL/分片轮转；指针失效返回 POINTER_EXPIRED，降级事实锚点。
- 索引：分片存储、只加载最近 N 条、原子写（临时文件 + rename）、禁止未验证脏数据入索引。

### 4.4 路径与 TOCTOU

- raw_pointer/artifact_pointer 白名单限制在 memory/ 下，realpath/resolve 校验防 ../ 与 symlink 穿越。
- 防 TOCTOU：打开文件句柄后校验 hash/快照读。
- 外部网页/工具内容标 untrusted；V1 尽量只做 schema 白名单结构化抽取，原文不进主控；不吹标签即隔离。

---

## 5. 检索防滚雪球与防自信幻觉

- 检索结果默认 ephemeral，不写回 B，下一轮丢弃。
- 固化条件：模型输出明确引用摘要实体（路径/ID/数字/报错串/[ref: sum_x]），且本轮检索/冷日志唯一命中、来源 hash 校验通过，才把指针固化进状态卡。
- 未引用或校验不过：拒绝固化，宁可下轮重查。
- 状态卡必须携带已归档范围声明（哪些轮次/文件已归档、需先调 time_context、不得凭记忆编造）。
- 防幻觉测试：询问归档事实时，看是否先调工具而非硬编。

## 6. 冷启动离线蒸馏（交接）

- 流程：
  1. 确定性脚本抽硬事实（正则/JSON/返回码/路径存在性/时间戳/tool_call_id/文件变更/报错串）；
  2. 便宜模型关思考分块 map-reduce 润色叙事；
  3. 生成状态卡 + 索引；
  4. 失败/超时/无法锚定 → 降级“硬事实清单 + raw_pointer”，不瞎编。
- 单次硬上限：最大读取字节/块数/输出 token/超时。
- 增量蒸馏：只处理上次 checkpoint 后新增日志；旧日志归档不动。
- run-ephemeral 工具结果进 L2：只抽状态变化/关键返回码/路径/ID/冷指针；原始大输出不喂润色模型。
- 优先级：冷日志离线蒸馏 > 旧缓存热时尾部追加触发；最坏接受一次重建，绝不反复。

---

## 7. 子代理协议与熔断

- 只回：status + result_summary(≤2000 tokens) + raw_log_pointer。
- 失败附：error_code + last_error_summary(≤300 tokens) + evidence_pointer。
- max_tokens_per_task 分级：light=4000 / standard=20000 / heavy=全局预算审批硬顶，与 result_summary≤2000 分开。
- artifact 二次拉取：expand_artifact(pointer, section, limit)，max_expand_calls=2，单次限额 2000，计入总预算。
- 熔断：max_steps、timeout、总 token 上限；失败只回状态与指针。
- 取消传播：主控超时/中断级联 cancel token，停后续步骤与重试；承认已发出的单次 LLM 请求无法撤回，不吹取消即停计费。
- 禁止原始刷屏日志回灌主上下文。
## 8. 双字段探针、预算与账本

- 探针位置：adapter/出口组装最终 payload 处。
- 裁剪前 rawPromptTokens（含工具 schema/隐藏前缀估算）；裁剪后 sentPromptTokens。
- 按 request 记录、按 turn 汇总；重试/流式中断单列。
- 对账主口径：真实 API usage；本地 tokenizer 偏差只作异常提示，不设死 5% 误报。
- 显式映射 cached 字段（OpenAI cached_tokens、Anthropic cache read/creation 等）；无字段只报裁剪量，不冒充命中率。
- 发送前预算预留：输入 + 最大输出 + 工具预估 + 子代理预算，先扣账本再发。
- 探针日志脱敏，不记密钥/PII，设保留期。

---

## 9. 验收、黄金集与基线

- 黄金集 30~50 条长会话任务，标注关键实体/路径/决策/未决项；定位回归守门，不作统计显著性结论。
- 固定条件：模型版本、温度、工具 mock/网络延迟、缓存冷热、A/B 交叉顺序。
- 确定性硬门禁：
  - sentPromptTokens 超 cap 通过率 100%；
  - 归档实体回取率 ≥95%（明确分母与版本覆盖）；
  - 成本/重复工具调用不退化超守门线；
  - 摘要自检通过率与抽样 diff 异常率。
- 必看任务指标：任务成功率、答案正确率、人工接管率、误降级率、重复工具调用次数、P50/P95 延迟、每百轮成本。
- 基线：全历史单会话 / 固定滑动窗口 / 简单滚动摘要 / 无状态卡纯 RAG / 本方案。
- 公开 benchmark 仅参考；私有长会话以自建复现实验为主。
- 成本明细含主链、子代理、后台摘要、冷蒸馏、重试；压缩重建单独记账。

## 10. Fail-Closed、恢复与单写队列

- 发送前 Guard：
  sentPromptTokens <= hardCap、前缀 manifest 匹配、状态卡/归档声明版本合法、工具输出已截断、crop_active=true、预算预留通过。
  任一失败本地拦截。
- 异常降级：停本轮、保留冷日志、用状态卡/冷蒸馏开小上下文或只读降级；绝不静默回退完整历史。
  实现阶梯（见 THOUSAND_TURN_PROTOCOL 附录 A.4）：`trim_card → escalate_cap（单列记账）→ stop`；前缀 hash 变化不降级、直接 fail-closed。
- 重启自检：manifest/CRC/SHA256 校验；坏 JSONL/半写摘要/孤儿 temp 隔离到 quarantine/；后台重建索引 + 只读兜底。
- 只读安全模式恢复出口：rebuild index / export state / start new run。
- 单写队列：
  - P0 前台（用户输入/工具循环/状态卡临界写/Guard）不可被后台阻塞；
  - P1 后台（摘要/冷蒸馏/索引重建）低优、可中断、可降级；
  - 队列满丢/延后 P1，绝不阻塞 P0。
- 崩溃原子性：每文件临时文件 + fsync + rename；大文件分段 + manifest 版本；启动恢复扫描 + 幂等键。
- cp.active 由启动自检 + 每请求 Guard 维护；未 true 禁止自动任务，只允许手动小会话/只读降级。

## 11. 目录结构（规划）

```text
general-super-agent/
├── docs/
│   ├── V1_CONTRACT.md
│   └── RELATED_WORK.md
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
├── LICENSE
└── README.md
```

- runtime/、真实 .env、原始日志、大 artifact 不进 Git，必须备份。

---

## 12. V1 实施顺序与明确不做

### Phase 0（先做，且是唯一必须先做完的）

1. 独立目录 + 备份/导出/校验脚本（最小恢复演练：导出 → 清空 → 恢复 → 校验通过）；
2. 出口裁剪 + raw/sent 双字段 + 发送前 Guard + 预算预留；
3. 手动状态卡（含冷日志指针）+ `/compact` 触发，压缩器可插拔接口先留桩；
4. 5 条真实任务对照，落真实 API usage，输出第一张 `raw` vs `sent` 与 `usage` 对账表；
5. 发版门禁：只要求「修完阻断最小闭环的 P0 + 跑出真实 usage」，不要求修完所有已知 bug；通过即发 `v0.1-alpha`。

### Phase 0 的验证口径

- 按 [THOUSAND_TURN_PROTOCOL.md](THOUSAND_TURN_PROTOCOL.md) 预注册：10 轮冒烟 → 50 → 200 → 1000；mock 只验管道，真实结论只认真实 API `usage`。
- 出口参数（soft/low 水位、经济学门禁、状态卡硬预算、`--margin` 与 `calib.max_ratio` 标定、真实 usage 对账、冷日志回查注入）以协议 **附录 A（v1.1 / A.6 / A.8）** 为准；最小 harness 与单测见 [experiments/](../experiments/)。
- v1.2 起：状态卡入卡必须带 `fact_id/evidence_hash` 锚点（拒入无证据行）、单写锁 + 崩溃恢复、`--tokenizer tiktoken`、冷日志专属 probe（与不裁的金丝雀分开记）。

### Phase 1–2

- 冷日志抽硬事实、摘要证据锚定、索引/恢复、子代理限长与熔断。

### Phase 3+

- 多适配器、黄金集回归、多 SA 编排（仅在前置验证通过后）。

### V1 明确不做

- **压缩算法实现 / 自建 compaction 引擎 / 替换宿主压缩器**（这是 adjacent projects 的职责，见 RELATED_WORK.md）；
- 多 SA DAG、WAL/CAS、Capability 沙箱、审批链、重型向量库；
- 自动支付/验证码/自动下单；
- 未实测的数字宣称。
