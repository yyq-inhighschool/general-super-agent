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

---

## 1. 为什么需要它

长对话 Agent 最终都会撞上四堵墙：

1. **上下文线性膨胀**：每轮重发历史，Token 成本与延迟一起上升。
2. **前缀缓存被动态内容击穿**：System Prompt 里改一个轮次/心情/时间戳，Prefix/KV Cache 全废，后端全价重算。
3. **记忆不是变脏就是变丢**：摘要丢关键路径/ID，检索结果滚成新的上下文垃圾；模型还会自信编造不存在的路径。
4. **为了不炸只能不停开新窗**：用户体验被切成碎片，“同一个它”消失，关系与项目连续性断裂。

`general-super-agent` 不追求“模型无限吞字数”，而是做一层会话外壳与出口治理层：

> 对外，一个会话聊到底；
> 对内，每次请求有边界；
> 记忆外置、按需回查；
> 缓存、状态、失败路径全部可审计。

---

## 2. 为什么叫 General

它不是 DSHBox 的单点补丁，而是面向本地 Agent 的通用会话外壳（压缩器可插拔）：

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
```

## 4. 五个核心原则

1. 单会话永续体验：对外同一个 conversation_id，不强制新开窗，不让用户手动贴交接卡。
2. API 出口硬裁剪：不靠无限大窗口硬扛；每次请求前裁剪，动态内容放尾部，稳定前缀字节冻结。
3. 外置记忆，不把模型当硬盘：热上下文、摘要状态卡、冷日志分层；按指针回查，不把几百万字全塞进每次请求。
4. 防自证闭环：裁剪前后双字段记录，与真实 API usage 对账；摘要优先脚本抽硬事实，便宜模型只润色；缺数据标 MISSING，不补数。
5. Fail-Closed 但有诚实边界：裁剪器失效、超预算、前缀不匹配就停发或降级，不静默回退完整历史；V1 防自家 bug，不吹防恶意绕过。

## 5. 它不是什么

- 不是单纯的上下文压缩工具：GSA 管的是会话外壳、出口预算、双字段审计与状态恢复，压缩只是可插拔的一环；
- 不是“让模型无损记住每个字”的神话；
- 不是自动交易 / 自动支付 / 自动点按外挂；
- 不是堆多 Agent、向量库、WAL/CAS/DAG 的 PPT 工程；
- 不是靠编造命中率与节省倍数制造热度的仓库；
- 当前只有 Phase 0 的最小实验 harness（`experiments/`，mock 模式跑通管道，52 条单测 + 6 条 CLI 单测 + 11 条图片单测 + 8 条图片集单测 + 9 条图片库单测 + 11 条图库表单测），**尚无一条真实 API 数据**；不是已实现产品。

## 6. Roadmap

- Phase 0 — 最小可观测出口：出站裁剪 + raw/sent 双字段 + 发送前 Guard + 手动状态卡 + 导出/恢复；5 条真实任务对照。
- Phase 1 — 单会话连续性：内部检查点/压缩（压缩器可插拔，默认留桩），不强制换窗；状态卡保留人格/关系/项目事实与证据指针。
- Phase 2 — 记忆与恢复：冷日志抽硬事实、摘要证据锚定、索引/备份/恢复、子代理限长回传。
- Phase 3 — 工程外骨骼：多适配器、黄金集回归、多 SA 编排（仅在前置验证通过后）。

**发版门禁**：修完阻断最小闭环的 P0 + 跑出真实 `usage`，即发 `v0.1-alpha`；不要求修完所有已知 bug。

**Phase 0 进展（2026-12-28）**：`experiments/` 已有可运行的千轮 harness v1.6（mock 10 / 50 / 1000 轮、图片 9 轮、图片集 5 轮、图片库 126 轮、图库有界 127 轮管道通过，52 条单测 + 6 条 CLI 单测 + 11 条图片单测 + 8 条图片集单测 + 9 条图片库单测 + 11 条图库表单测），
4 个 P0（经济学门禁与状态卡硬预算、真实 usage 对账、冷日志回查、Guard 降级出口）已修，并补了 AB 前缀连续性记账、标定最小样本/滚动窗口、cached 多供应商映射、回查片段硬上限与 untrusted 标记、cap 升级硬顶；
v1.2 又落了四件无 key 也能做的：状态卡 `fact_id/evidence_hash` 锚定 + 拒入、单写锁与崩溃恢复扫描、`--tokenizer tiktoken` 真分词器、冷日志专属 probe 与 `--recall-max-tokens 0` 消融；对外入口是 `experiments/cli.py`（`run/status/verify/export/import`）；
v1.2.1 另加 `--provider mimo` 预设（小米 MiMo，OpenAI 兼容；请求体差异与价目见实验 README 与协议 A.9）。
v1.3 加**图片管理**：原图按 sha256 存 blob（去重），进上下文的是文字摘要（`--image-summary-max-tokens`，默认 80）；只在 `image_probe` 轮才回看原图，细读结果仅当轮注入、用完丢弃（`--image-max-views` 默认 8、`--image-view-max-tokens` 默认 200）；`cli verify` 第 10 条查「摘要在账、原图未进 history」（见协议 A.10）。
v1.4 加**图片集**：同一轮 ≥2 张图标成一个图片集，合成一个硬上限 200 tokens 的文字块（最多展开 8 张；放不下就退成 id+指针，再放不下只计数），图再多也不会把上下文撑爆（见协议 A.11）。
v1.5 加**图片库**：图再攒到上百张也只常驻磁盘（`state.images` 编号 1..N + `images/blobs/`），不占上下文；找旧图用 `image_find` 按关键词检索摘要（top-5、块 ≤ 160 tokens、仅本轮、不写 history），命中带 `[id]` 再 `image_probe` 看原图；`cli verify` 第 11 条查图库（见协议 A.12）。
v1.6 治**图库堆积把缓存撑爆**：图库唯一账本移到磁盘上的语义表 `album.tsv`（每图一行：编号 / id / 标签 / 摘要 / 状态，**不进上下文**，每轮只追加变化行、超限自动压实）；`state.images` 只留最近 64 条热区、原图只留最近 96 张（更老的删原图、表行保留），`state.json` 与 `images/blobs/` 都不再随图库张数线性涨；表只在模型自己调 `image_find`（按关键词取行）或 `image_probe`（原图已清则按表那一行转述）时才取用（见协议 A.13）。
**下一步是 real50**，在此之前本仓库没有任何真实 API 数字，`cached` 与 `api_prompt_tokens` 一律记 MISSING。

**v1.3/v1.4 图片示例**（`experiments/data/images/`，mock fixture）：图只把「文字摘要」放进上下文，原图留在 blob 里，只有 `image_probe` 轮才回看；三张一起上传时合成图片集 `set-1`（见 `runs/setdemo`，130/200 tokens）：

| 监控面板 `img1.png` | 发布单 `img2.png` | 值班表 `img3.png` |
|---|---|---|
| ![监控面板](experiments/data/images/img1.png) | ![发布单](experiments/data/images/img2.png) | ![值班表](experiments/data/images/img3.png) |
| 入上下文：`监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h`；T4 回看原图 → `rollback（回滚）` | 入上下文：`发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30`；T7 回看原图 → `pending（待审批）` | 入上下文：`值班表截图：主值班 ops-7，备份 ops-9，窗口 11-30`；图片集 T4 回看原图 → `backup：ops-9（备份）` |

完整技术契约、消息生命周期、探针口径、Fail-Closed 与验收标准见 [docs/V1_CONTRACT.md](docs/V1_CONTRACT.md)；相邻项目与共存边界见 [docs/RELATED_WORK.md](docs/RELATED_WORK.md)；千轮实验协议与最小 harness 见 [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.md) 与 [experiments/](experiments/)。

---

## 你的图片去了哪里？

<h1 align="center">0 字节</h1>

<p align="center"><sub>每次对话请求里携带的原图字节</sub></p>

图片进来，先按 sha256 存进本地 blob；上下文里只留**一行文字摘要**（≤ 80 tokens）。
旧图被折叠，摘要里的 `att://` 指针还在，图片没有丢。
真要看清细节，才在 `image_probe` 轮回看原图：单次 ≤ 200 tokens、整 run ≤ 8 次，看完即弃，不写回历史。
多张图一起进来，就标成一个**图片集**：一块文字、整块 ≤ 200 tokens、最多展开 8 张，放不下的只记编号——图再多也撑不爆上下文。
**长期攒到上百张也一样**：图库只占磁盘（编号 1..N + blob），每轮带的是文字不是图；要找旧图，`image_find` 按关键词在摘要里检索，回来几行带编号的摘要（top-5、整块 ≤ 160 tokens、只在本轮），再拿编号 `image_probe` 看原图。
**攒到上千张也不爆缓存**：图库改成磁盘上的一张语义表（每图一行：编号 / id / 标签 / 摘要 / 状态），**表不随每轮请求带上**，模型要哪张自己调 `image_find` / `image_probe`；`state.json` 只留最近 64 条热区、原图缓存只留最近 96 张（更老的删原图、表行保留），原图没了就按表里那一行转述回答。
126 轮传 120 张图（cap 800，v1.5 快照）：状态卡里 **0 条** `att://`、单轮最大 sent 711/727 tokens，检索 `AB-097` / `#42` 一次命中（`runs/albumdemo`）；
127 轮（v1.6）：语义表 120 行、热区 64 / 冷 32 / 清原图 24，最大 sent 714/727，第 127 轮回看已清理的第 1 张走表转述 120/200 tokens（`runs/gcdemo`）。

> 原图只在生成摘要时被看一次，此后每次请求带的是文字，不是像素。
> 账本字段 `bytes_sent` 恒为 0（`runs/imgdemo` / `runs/setdemo` / `runs/albumdemo` / `runs/gcdemo`，mock fixture）；示例图见上文「v1.3/v1.4 图片示例」与 [`experiments/README.md`](experiments/README.md)。

---

## 7. 已知边界（诚实声明）

- 单次模型窗口仍有物理上限；“聊一辈子”靠外置记忆与内部检查点，不靠无限输入。
- 摘要与压缩必然有损；需要冷日志回查与证据锚定兜底。
- 上下文过长仍会导致注意力稀释与幻觉，必须持续测试，不承诺零失误。
- 数据缺失必须标 MISSING，不允许模型补数。
- 当前没有实测性能数字；README 只描述设计与目标。

## 8. 设计宣言

模型只是脑子，不是永久数据库。
记忆、裁剪、状态、恢复和审计，必须是系统。

一个会话聊到底；每次请求有边界；每个结论有证据。

## License

MIT — 见 [LICENSE](LICENSE)。

## 写在最后

至此readme完结，如果你在未成型之前就看到了这个，很欢迎您留下宝贵的意见，我是一个高中生，这是我花了一个月构建的框架，接下来一个月我将重点在保证数据真实的情况下验证是否正确，感谢您看到这里
