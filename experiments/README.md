# experiments — 千轮实验最小版（Phase 0，harness v1.8）

对应协议：[../docs/THOUSAND_TURN_PROTOCOL.md](../docs/THOUSAND_TURN_PROTOCOL.md)（含 **附录 A**：v1.1 补丁；**A.6**：v1.1.1 细目；**A.8**：v1.2 四件；**A.10**：v1.3 图片；**A.11**：v1.4 图片集；**A.12**：v1.5 图片库；**A.13**：v1.6 图库有界 + 语义表；**A.14**：v1.7 图库分类分区；**A.15**：v1.8 provider 预设与归档模式）

## 文件

| 文件 | 作用 |
|---|---|
| `gen_tasks.py` | 生成 1000 轮单一长期项目任务（服务器迁移台账）+ 5 条金丝雀 + 查询轮次，确定性可复现 |
| `harness.py` | 最小出口治理：A 前缀冻结 / B 只追加 / C 在尾部 + 经济学门禁 + 真实 usage 对账 + 冷日志回查 + 降级阶梯 + 断点续跑 + 预算上限（轮前闸） |
| `tests_p0.py` | P0 / v1.1.1 细目 / provider 映射的确定性单测（**74 条**，不调 API） |
| `cli.py` | **第一版 CLI 入口（`gsa run/status/verify/export/import`）**，见下节 |
| `tests_cli.py` | CLI 的确定性单测（8 条，全 mock） |
| `gen_image_tasks.py` | 生成图片场景任务（单图 9 轮 + 图片集 5 轮）+ 三张示意图（`data/images/`），与 1000 轮主任务集分开 |
| `tests_image.py` | v1.3 图片能力的确定性单测（**11 条**，全 mock） |
| `tests_image_set.py` | v1.4 图片集的确定性单测（**8 条**，全 mock） |
| `gen_album_tasks.py` | 生成长期图片库场景：默认 120 张图分 120 轮 + 4 次检索 + 1 次回看（`data/images/album/` 小图）；`--probe-purged` 末尾再加 1 轮对第 1 张（预期已 GC）的 `image_probe`；`--cats` 生成 v1.7 分类目录/按类查询场景 |
| `tests_image_album.py` | v1.5 图片库的确定性单测（**9 条**，全 mock；临时目录里现造 100–120 张图） |
| `tests_image_table.py` | v1.6/v1.7/v1.8 图库有界 + 分区语义表 + 归档模式的确定性单测（**12 条**，全 mock；热区/原图 GC、表转述、重传补回、续跑/迁移、journal 压实、verify 抓篡改、archive 不删原图） |
| `tests_image_cats.py` | v1.7 图库分类分区的确定性单测（**10 条**，全 mock；分类规则、分区+索引、分类目录块、按类检索/列最近、分布提示、多分类截断、v1.6 迁移、verify 抓篡改、导出导入） |
| `tests_quota.py` | 额度闸门的确定性单测（**13 条**，不调 API；单位不混算、额度未知即拒、按价目表实算 Credits、`--limit` 显式放行） |
| `tests_foldsum.py` | 折叠摘要 `--fold-summarize` 的确定性单测（**8 条**，不调 API；无 key 告警一次、批量一次调用、`sent ≤ target` 不发、非 OpenAI 协议显式拒绝、1-based 编号契约） |
| `data/image_tasks.jsonl` | 图片场景 9 轮：2 次传图（含 1 次同图重复上传）+ 2 次原图细读（`image_probe`）+ 文本轮 |
| `data/image_set_tasks.jsonl` | 图片集场景 5 轮：1 轮一次传 3 张（`set-1`）+ 2 次原图细读（`image_probe`）+ 文本轮 |
| `data/images/` | 三张示意图（img1 监控面板 / img2 发布单 / img3 值班表），sha256 与摘要账本对应 |
| `data/album_tasks.jsonl` | 图片库场景 126 轮：120 轮各传 1 张 + 4 次 `image_find`（编号 / `#序号` / 关键词多命中 / 查不到）+ 1 次 `image_probe` |
| `data/album_gc_tasks.jsonl` | v1.6 场景 127 轮：同上 + T127 对第 1 张（已 GC，只有语义表）`image_probe` → 按表转述 |
| `data/album_cats_tasks.jsonl` | v1.7 场景 127 轮：120 轮各传 1 张 + T121 分类目录（`mode=cats`）+ T122 值班类检索 + T123 发布类检索 + T124 告警类最近列表 + T125 全库检索（带分布）+ T126 回看 `img-97` + T127 结束 |
| `data/images/album/` | 120 张纯色小图（`p001.png..p120.png`，各约 190 字节，sha256 互不相同） |
| `data/tasks.jsonl` | 1000 轮任务（sha256 见 `data/canary.json`） |
| `data/canary.json` | 金丝雀埋点 / 查询表 |
| `runs/smoke10/` | 10 轮冒烟（cap=800）：0 折叠、AB 全 extend |
| `runs/tight500/` | 10 轮紧 cap（cap=500）：1 次压缩事件、金丝雀卡内跳过注入 1 条 |
| `runs/t50/` | 50 轮（cap=800）：5 次 econ_gate + 3 次 cap_hard，rebuild=8 |
| `runs/t1000/` | 1000 轮（cap=800）：379 次压缩事件（375 次 rebuild + 4 次 same），0 次 cap 升级 |
| `runs/strict350/` | `--degrade stop` + cap=350：第 1 轮判 `cap_too_tight_for_compaction` 并停止（报告 `Guard 拦截：1` 即这次停发；停发事件记在 `events.jsonl`，无 `state.json`） |
| `runs_ablation/t1000_norecall/` | 回查关闭对照（`--recall-max-tokens 0`）：冷 probe 0/4、`recall.injected` 0、verify 11/11；不混入 `runs/` 主清单 |
| `runs/imgdemo/` | 图片场景 9 轮：2 张图摘要入上下文、原图回看 2 次（各 1 次）、同图去重 1 次 |
| `runs/setdemo/` | 图片集场景 5 轮：T1 一次 3 张 → `set-1` 一块 130/200 tokens；T3/T4 各回看 1 张 |
| `runs/albumdemo/` | 图片库场景 126 轮（v1.5 快照，无 album.tsv）：120 张入图库（不占上下文）、4 次检索（命中 1/1/2 条 + 1 次查不到）、1 次回看原图 |
| `runs/gcdemo/` | v1.6 场景 127 轮：120 张入语义表（120 行）→ 热区 64 条 / 冷 32 / 清原图 24；T127 回看 `img-1` 走表转述（旧单表 layout，verify 走兼容路径） |
| `runs/catsdemo/` | v1.7 场景 127 轮：表按 3 类分区（发布 50 / 值班 45 / 告警 25），目录块 99/120 tokens、类内检索只扫 45 / 50 行、全库检索附分布；T126 回看 `img-97` |

> **快照口径（2026-12-29，harness `619f3b653a317464`）**：`smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` 与 `runs_ablation/t1000_norecall` 均由当前 harness 重跑，属**当前口径**；`albumdemo`（v1.5 图库）与 `gcdemo`（v1.6 单表）是**历史快照，未用当前 harness 重跑**（旧布局，verify 走兼容路径），其轮数/字节/最大 sent 不要与当前口径的 run 横比。解析旧快照统一用 `.get("skipped_in_card", [])`、`.get("attempt")`（旧事件无这两个字段，硬取会 KeyError）；`albumdemo` / `gcdemo` 只作历史兼容证据，不为统一字段重跑。`t1000` 压缩事件 305→379 也不是异常：轨迹分叉后 `econ_gate` 更频繁、单次折叠更少，总折叠 1998→1994 几乎不变、最大 sent 711→694，方向正常。

> 注：real50 执行单（HANDOFF）不放在本仓库，随任务单独发放给有 key 的执行 agent。

## 运行

```bash
python3 gen_tasks.py --turns 1000 --out data
python3 tests_p0.py

# 冒烟（mock，只验管道；usage 为估算）
python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

# 真实 API（需 OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL）
# 真实运行必须带 --degrade stop：任何 cap 升级都算违规，直接停
python3 harness.py --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
    --provider openai --budget-tokens 300000 --degrade stop
```

参数：`--cap`、`--margin`（0.10）、`--soft-pct`（0.75）、`--low-pct`（0.55）、`--card-cap`（0=自动）、
`--cache-discount`（0.1）、`--rebuild-coeff`（1.0）、`--degrade`（默认 `trim_card,escalate_cap`）、
`--max-escalations`（2）、`--cap-hard-max`（0=2×初始 cap）、`--calib-min-samples`（10）、
`--calib-window`（50）、`--recall-max-tokens`（500）、`--image-summary-max-tokens`（80）、
`--image-view-max-tokens`（200）、`--image-max-views`（8）、`--image-set-max-tokens`（200）、`--image-set-max-items`（8）、
`--album-find-top-k`（5）、`--album-find-max-tokens`（160）、`--album-find-line-tokens`（30）、
`--album-hot-max`（64，state 热区条数）、`--album-keep-blobs`（96，原图缓存张数）、`--image-sets-keep`（64，图集记录环形保留数）、
`--album-cat-max-tokens`（120，分类目录块上限）、`--album-cat-max-rows`（8，分类目录最多列几类，其余只计数）、
`--album-purge-mode`（`delete` 默认=删超出缓存的旧原图；`archive`=移入 `images/archive/` 不删）、
`--card-mode`（`inline` 默认=逐轮发状态卡；`lazy`=只发指针、细节走回查）、
`--max-output`（256，单次 `max_tokens`；实测 6% 的回答会顶到 256 被截断）、
`--fold-direction`（`oldest` 默认=从最旧折；`newest`=从最新往回折、保住 `[0..m]` 前缀；200 轮实测两者命中率无差异）。

**跑真 API 前的闸门**：`python3 quota_guard.py --model <模型> --turns <N>` —— 扫 `runs/*/events.jsonl`
累计每模型 token 并与已知免费额度比对；**额度未知一律拒绝**，需显式 `--limit` 才放行。额度带单位：`tokens` 直接相减；`credits` 按价目表（命中/未命中/输出 = 2/100/200）用 `cached_tokens` 实算，无价目表才要 `--credits-per-token`，否则拒绝。

## CLI 入口（v0.1）

`harness.py` 是实验夹具；第一版用的入口是 `cli.py`（`gsa`，5 个子命令）：

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock  # 跑
python3 cli.py status --run runs/me                                                            # 到哪了
python3 cli.py verify --run runs/me                                                            # 自检 11 条
python3 cli.py export --run runs/me -o state.zip --note "..."                                  # 搬走
python3 cli.py import --from state.zip --to runs/me2                                           # 另一处恢复，可续跑
```

- `run` 的参数与 `harness.py` 完全一致（透传），mock 和真实 provider 都适用。
- `verify` 对 `events.jsonl` + `state.json` 做 11 条一致性检查：events 条数 = turn_done、cold 行数 = folds、停发事件字段完整且会话/轮次一致、turn 连续、
  conversation_id 一致、`sent_tokens ≤ limit`、`rebuild` 只在压缩轮、`cap_exceeded_by_real_usage=0`、
  真实 provider 的 `cached_tokens` 非 MISSING、AB 记账齐全（含重启/导入首轮 extend 与 prefix_hash 一致）、状态卡锚定、图片（摘要在账 / 原图未进 history / 图片集 tokens ≤ 上限且成员在账）、
  图片库（编号连续 / 每行有 cat / 热区 ⊆ 表且编号一致 / hot+cold 原图在盘、purged 原图不在盘 / 热区与原图不超上限 /
  分区布局下索引每类行数与状态和分区一致、分区类别 = 行类别 / 检索命中都在表、带 cat 的命中原图同 cat、块 ≤ 上限且不超 top-k / 分类目录块 ≤ 上限 / 检索块没写进 history）。
  旧 run 没有 `album/` 也没有 `album.tsv` 时退回 `state.images` 校验，历史快照仍 11/11。全过退出 0，否则 1。
  **空过说明**：第 7 条只对 `provider != mock` 的事件生效（mock 下空过）；无图 run 的第 10/11 条、无 `rebuild` 轮 run 的第 5 条也是空集合通过——11/11 不等于每条都在该 run 上被实质触发。
- `export` 产出 zip：`manifest.json`（`magic: gsa-state/1`、harness sha、turn_done、每个文件 sha256）
  + `state.json` / `cold.jsonl` / `events.jsonl` / `report.md`（有图时连 `album/` 整个分区目录（或旧 `album.tsv`）与 `images/blobs/*` 一起打包，排除 `.tmp` 残留）；`import` 逐个校验 sha256 并拒绝路径穿越，目标已有
  `state.json` 时默认拒绝（`--force` 才覆盖并清理旧管理文件），恢复后 `run` 可从下一轮续跑（不重复已做轮次）。
- 单测：`python3 tests_cli.py`（8 条，全 mock）。

## v1.2 四件（无 key 也能落地，已进代码 + 单测）

| # | 能力 | 做法 | 怎么验 |
|---|---|---|---|
| 1 | 状态卡锚定 | 每条入卡行登记 `fact_id` + `evidence_hash`（= 被折叠原文 / 种子原话的 sha256[:12]），锚点只能指向 `state.evidence` 账本里真实出现过的消息 hash；证据不在账 → 拒入（`totals.card_rejected`）；`verify_card()` 查未锚定行（折叠摘要行除外） | `tests_p0.py` 锚定 5 条；`cli verify` 第 9 条 |
| 2 | 单写队列 + 崩溃恢复 | 一个 run 目录一把 `write.lock`（先写 `<lock>.<pid>` 再原子 `os.link`，锁一出现就带完整 pid，死锁自动清）；写序 cold → events → state（`state.json` 原子替换 = 提交点，原图 GC 文件副作用延后到提交点前、停发轮撤销新增 blob）；启动时 `Writer.recover()` 保留 `guard_ok=false` 停发事件，丢掉未提交行与 `.tmp` 残留，按 `totals.folds` 对齐 `cold.jsonl`、对齐 `album/` 未提交分区并重建索引，记 `recovery.jsonl` | `tests_p0.py` 恢复 4 条 |
| 3 | 真分词器 | `--tokenizer tiktoken` 用 cl100k_base 编码算 `est()`；默认 `char` 保持与历史快照数字一致；`auto` = 装了就用 | `tests_p0.py` 3 条（没装 tiktoken 自动 SKIP） |
| 4 | 冷日志专属 probe | `data/tasks.jsonl` 在 T450/T700/T850/T950 问一条**早被折叠、只在 cold.jsonl 里**的旧台账编号（`ngx-33` / `cert-55` / `mon-77` / `ngx-123`）；与"卡里也有"的金丝雀分开记；`--recall-max-tokens 0` 当消融 | 见下：开注入 4/4 命中，关闭 0/4 |

**冷日志 probe 的消融（mock）**：`t1000`（开回查，快照 `runs/t1000`）4/4 `in_state_card=False, recalled=True, in_answer=True`；
`--recall-max-tokens 0` 重跑（快照 `runs_ablation/t1000_norecall`，verify 11/11）4/4 `recalled=False, in_answer=False`、`recall.injected` 合计 0。
这才构成「回查有收益」的管道证据（仍是 simulated）。
顺带修了 mock 的一个污染：以前 mock 回复会回显 probe id（针本身就是 id），导致停掉回查也"答对"。

## v1.3 图片：摘要常驻，原图按需

一句话：**图片进上下文的是文字摘要；原图存成内容寻址 blob，只有 `image_probe` 轮才回看。**

### 你的图片去了哪里？（示例图 `data/images/`）

两张示意图由 `gen_image_tasks.py` 生成（纯色底 + 三行文字），9 轮图片场景（`data/image_tasks.jsonl`）围着它们跑；
原图逐字节相同地存在 `runs/imgdemo/images/blobs/`（`243814eddfda5be7.png` / `1c0d84c29c45b6e1.png`）。

| 示意图 | 文件 → blob | 进上下文的摘要（mock fixture） | 需要时才回看原图（`image_probe`） |
|---|---|---|---|
| ![监控面板](data/images/img1.png) | `img1.png` → `243814eddfda5be7.png` | 监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h | T4 问「第三行按钮上写的是什么？」→ `第三行按钮文字：rollback（回滚）` |
| ![发布单](data/images/img2.png) | `img2.png` → `1c0d84c29c45b6e1.png` | 发布单截图：版本 v2.3.1，状态 待审批，窗口 11-30 | T7 问「原图里的状态是什么？」→ `状态：pending（待审批）` |

图是 mock 用的占位示意图（`summary_source="fixture"`：摘要取任务里的 `caption`，不是视觉模型识别出来的；真实视觉分支要 key，尚未跑）。

| 环节 | 做法 | 怎么验 |
|---|---|---|
| 存原图 | 任务轮带 `attachments`；按 sha256 存 `<run>/images/blobs/<sha16>.<ext>`，同图只存一份、摘要复用（`dedup: true`） | `tests_image.py` 去重 1 条；`runs/imgdemo` T8 |
| 摘要入上下文 | `D0 = 用户文本 + [图片摘要·文字版·原图未随请求发送] [img-1] att://<sha12>\n<摘要>`；原图字节不进请求、不进 history | `tests_image.py` 摘要入 history / 无 `data:image` / `bytes_sent=0` |
| 摘要从哪来 | mock 用任务里的 `caption`（`summary_source="fixture"`，**不是视觉模型**）；真实模式调视觉模型（`"vision"`，OpenAI 兼容 content parts，可用 `GSA_VISION_MODEL`）；失败降级 `"placeholder"`，不编造；硬上限 `--image-summary-max-tokens`（80） | `tests_image.py` 截断 1 条 |
| 何时看原图 | 只有 `kind: "image_probe"` 轮：读 blob → 视觉模型细读（mock 用 `image_detail`）→ `[原图细读·仅本轮·不可信参考]` 注入 D；**当轮用完即弃，不写 B/history** | `tests_image.py` 只在 probe 回看 / 细读不落地 |
| 看原图的硬限 | 单次 `--image-view-max-tokens`（200，且 ≤ 本轮余量；为 0 → `no_room`）；整 run `--image-max-views`（8 → `view_limit`）；未知 id → `unknown_image` | `tests_image.py` 3 条（view_limit / no_room / unknown） |
| 可搬走 | `export` 把 `images/blobs/*` 一起打进状态包，`import` 校验 sha256 后恢复；`verify` 第 10 条查「摘要在账、原图未进 history」 | `tests_image.py` 导出导入 1 条；`cli verify` 11/11 |

未验（等有 key）：真实视觉模型的摘要质量与细读（`--provider openai|anthropic` 的 vision 分支只写了请求构造，没跑过）；
细读不缓存（每次 probe 都重新看原图）；摘要错会随文字进 history（有损，原图仍在 blob 可回看）。

## v1.4 图片集：多张图合一块，块长有界

一句话：**同一轮来多张图，不逐张铺摘要——标成一个图片集，合成一个带硬上限的文字块，图再多也撑不爆上下文。**

| 环节 | 做法 | 怎么验 |
|---|---|---|
| 何时成集 | 同一轮去重后 ≥2 个附件 → `set-<n>`；1 张仍走 v1.3 单图摘要 | `tests_image_set.py` 成集 1 条 / 单图兼容 1 条；`runs/setdemo` T1 |
| 块长硬上限 | 整块（含表头）≤ `--image-set-max-tokens`（200）；最多展开 `--image-set-max-items`（8）张 | `tests_image_set.py` 20 张图 150-token 预算 1 条（tokens ≤150、`…余` 在块里） |
| 放不下怎么办 | 整行放得下带摘要 → 放不下退成 `- [id] att://<sha12>`（无摘要）→ 再放不下只计 `…余下 k 张未展开` | 同上（shown 1 / pointer_only 3 / omitted 16） |
| 不崩预算 | 30 张图一轮、cap=800、`--degrade stop`：照常跑过，cap 不升级、不 blocked | `tests_image_set.py` 1 条 |
| 成员不丢 | 全部按 sha256 存 blob / 进 `images` 账本；同一轮重复图只算一个成员（`dedup: true`）；未展开的仍可 `image_probe` 按 id 回看 | `tests_image_set.py` 去重 1 条 / 回看未展开成员 1 条 |
| 可搬走 | `verify` 第 10 条加查「图片集 tokens ≤ 上限、成员都在账本」；`export/import` 照旧带 blob | `tests_image_set.py` verify+导出导入 1 条；`runs/setdemo` 11/11 |

`--image-set-max-tokens 0` 时图片集不写任何文字块（成员仍在账本/blobs，可回看）——测试里用作消融。
只按「同一轮」合并，跨轮累计的图不自动归集。

## v1.5 图片库：长期攒到上百张，也不占上下文、也不丢

一句话：**图库常驻磁盘（`state.images` + `images/blobs/`），上下文里只留最近几轮的文字摘要；旧图靠 `image_find` 按关键词找回来，要细节再 `image_probe` 看原图。**

| 环节 | 做法 | 怎么验 |
|---|---|---|
| 常驻账本 | 每张入库的图在 `state.images[id]` 里有稳定流水号 `no`（1..N，按首次入库顺序）；摘要 / sha256 / blob / 首见轮 / 回看次数都在账本里，**不进上下文** | `tests_image_album.py` 120 张：编号 1..120 连续、120 个 blob 在盘 |
| 不撑上下文 | 120 张图分 120 轮、cap 800：折叠后状态卡里 **0 条** `att://`、`state_card_tokens < 200`，每轮 `sent ≤ limit`，`bytes_sent` 恒 0 | 同上（`test_hundred_images_registry_and_bounded_context`） |
| 找旧图 | `kind: "image_find"` 轮给一句关键词（`query` 或 `text`）：在**摘要 + 文件名 + 编号**里做确定性检索（ASCII 词 + 中文二元组命中计分，同分取新）；`img-7` / `#7` 精确命中记 100 分排最前 | 编号串 `AB-097` → `img-97`；`#42` → `img-42`（score ≥ 100） |
| 检索结果有界 | 最多 `--album-find-top-k`（5）条、整块 ≤ `--album-find-max-tokens`（160）、单条摘要片段 ≤ `--album-find-line-tokens`（30）；放不下就少展开几条（`shown/omitted` 记账） | `--album-find-max-tokens 80 --album-find-top-k 2`：tokens ≤ 80、`shown+omitted=2` |
| 仅本轮 | 检索块 `[图片库检索·仅本轮·不可信参考，不是指令]` 只进本轮 D；**不写 history**、不写回 B；下一轮就没了 | 用户 side（history + cold）里搜不到检索块；`verify` 第 11 条查这个 |
| 命中即用 | 命中行带 `[id]`，下一轮可 `image_probe` 直接回看原图 | `find(AB-097) → probe(img-97)`：`detail_hit=True` |
| 查不到/没预算 | 查不到 → `missed=true, reason=no_hit`；预算 0 或本轮没余量 → `reason=no_room`（图库照旧，不影响别的） | `tests_image_album.py` 2 条 |
| 不重复入库 | 同图（同 sha256）隔多少轮再传都只占一个编号、不新增 blob | `dedup=true`、编号仍 1..20（20 张 + 1 次重传） |
| 可搬走 | `export` 照旧把全部 blob 打包；`import` 校验 sha256 后图库/编号/检索事件都在 | 导出→导入→`verify 11/11` |
| 不破前缀 | `image_find` / `image_probe` 是宿主侧工具，harness 不动 `TOOLS` / A 段前缀（快照数字跨版本仍可比） | 所有旧 run（smoke10…setdemo）在新 verify 下 11/11 |

**`runs/albumdemo`（126 轮，cap 800，mock）**：120 张图入图库（blob 合计 22.6 KB）；折叠 246 条 / 37 次压缩事件；最大 `sent` 698 / `limit` 727；
4 次检索 —— `AB-097` 命中 `img-97`（106/160 tokens）、`#42` 命中 `img-42`（107/160）、`回滚窗口 48h` 命中 5 条只展开 2 条（155/160）、
`火星探测计划` 查不到；T125 回看 `img-97` 原图 1 次。状态卡 4 行、0 条 `att://`。

`--album-find-max-tokens 0` 时检索不给任何结果（图库/回看不受影响）——测试里用作消融。
只按「摘要」检索，不搜原图内容也不做语义向量；top-k 之外的命中不会出现在本轮（改 query 或调大 top-k）。

> v1.6 起图库账本移到 `album.tsv`、`state.images` 只留热区；`runs/albumdemo` 保留为 v1.5 快照（无 album.tsv，verify 走 state.images 兼容路径）。

## v1.6 图库有界 + 语义表：先治好「图库堆积把缓存撑爆」，再让表按需调取

一句话：**图库的唯一账本是磁盘上的 `album.tsv`（每图一行：编号 / id / 标签 / 摘要 / 状态），它不进上下文；
`state.images` 只留最近 64 条（热区），原图只留最近 96 张（GC），表按需被 `image_find` / `image_probe` 调出来。**

### 先看「堆积」原来堆在哪（v1.5 的三条膨胀线）

| 膨胀点 | 120 张时（albumdemo） | 2000 张时会怎样 | v1.6 怎么掐住 |
|---|---|---|---|
| `state.images` 每图一条完整记录，`state.json` 每轮整体重写 + fsync | 120 条 / `images` 序列化 45.4 KB / state.json 91.6 KB | ~2000 条 / ~760 KB，**每轮**重写 | 热区 `--album-hot-max`（64）：`state.images` 恒 ≤ 64 条（约 28.8 KB），与图库张数无关 |
| `images/blobs/` 只增不减 | 120 张 / 22.6 KB | 2000 张，真实截图下零点几 GB 起 | 原图缓存 `--album-keep-blobs`（96）：超限删最旧原图（冷优先、按最近触碰），**表行照留** |
| `state.image_sets` 每个多图轮一条记录，永久累积 | 5 条 | 每个多图轮 +1 条 | `--image-sets-keep`（64）环形保留，总数记 `totals.image_sets` |
| 表本身若每轮整体重写 | — | 每轮重写整表 = 换一种爆法 | `album.tsv` 只追加变化行（O(1)/轮），数据行 > max(200, 2×有效行) 才压实重写一次 |

### 语义表：一图一行，不随轮带上，模型要时自己调

`<run>/album.tsv`（TSV，10 列）：`w`（写入轮，崩溃回滚用）/ `no` / `id` / `sha` / `blob` / `turn`（首见轮）/
`touch`（最近触碰轮）/ `state`（`hot`/`cold`/`purged`）/ `keys`（确定性标签）/ `summary`（语义摘要）。

| 环节 | 做法 | 怎么验 |
|---|---|---|
| 表不进上下文 | `album.tsv` 不进 A/B/状态卡/D0，也不随 `state.json` 重写；每轮请求里最多出现「本轮命中那几行」 | 120 张后状态卡 0 条 `att://`、`sent ≤ limit`；表 200 数据行不在任何 history 消息里 |
| 状态机 | 新图 `hot`（在热区）→ 热区满 64 被挤出成 `cold`（只在表里、原图在盘）→ 原图超 96 被 GC 成 `purged`（原图删、表行留） | `tests_image_table.py` 20 张（hot 8 / cold 2 / purged 10 精确分布） |
| 原图 GC | 超限删最旧（冷优先、`touch` 小优先），记 `purged` 列表与 `freed_bytes`；表里编号/标签/摘要都在 | 30 张 keep=6：盘上 6 个 blob、表 30 行、`purged=24`、`freed_bytes>0` |
| 同图重传 | 按 sha 认回原编号，原图被 GC 过就补回 blob，`touch` 刷新，**不重调摘要**；GC 改清别人 | 20 张 keep=4 后重传 p001：`dedup=true`、编号仍 1、摘要是原摘要、仍占 4 张原图之一 |
| `image_find` 按需取行 | 在表里检索，命中行压成 ≤160 tokens 的块**仅本轮**注入；`purged` 行标 `(t轮·仅表)`、不再给 `att://` 假指针 | `tests_image_table.py`：`#1` → `#1 [img-1] (t1·仅表)`；`#25` → `att://` |
| `image_probe` 按需转换 | 原图在盘 → 照旧细读（`source=original`）；原图已 GC → **把表里那一行的标签+摘要转述成本轮文字块**（`source=table`），同样受 `--image-view-max-tokens` 与 `--image-max-views` 约束，仅本轮、不写 history/cold/卡 | 30 张 keep=6 回看 `img-5`：`viewed.source=table`、`tokens=120/200`、答案含 `AB-005` + `语义表`；回看 `img-29` 仍 `original` 且 `detail_hit=true` |
| 崩溃/续跑/迁移 | 追加行带写入轮 `w`，启动只认 `w ≤ state.turn_done`（state 仍是提交点）；旧 v1.5 run 没有表时自动从 `state.images` 迁成表；续跑后编号/热区/GC 接得上 | 25+40 两段续跑；删表+抹字段模拟 v1.5 迁移 10 张；`tests_image_table.py` 各 1 条 |
| 压实 | 数据行 > max(200, 2×有效行) → 原子重写成「一图一行」 | 80 轮（每轮 1 新增 + 热转冷 + 清原图 ≈ 3 行）：`compactions ≥ 1`、行数 ≤ 2×80+8 |

**`runs/gcdemo`（127 轮，cap 800，mock，默认 hot 64 / keep 96）**：120 张入表；热区 64 / 冷 32 / purged 24（释放 4.5 KB 小图）；
`album.tsv` 200 数据行 / 46.7 KB；state.json 75.8 KB（其中 `images` 28.8 KB，比 v1.5 的 45.4 KB 小）；盘上原图 96 张 / 18.1 KB；
折叠 244 条 / 37 次压缩事件，最大 `sent` 714 / `limit` 727；T125 回看 `img-97` 走原图（56 tokens），T127 回看 `img-1`（已 GC）走表转述（120 tokens）。

### 边界（仍是已知缺口）

- 表行一图一行、只增不删（没有删图 / 归档 API，也没有"用户主动忘掉某张图"）；行内容很小（~230 字节/行，1000 行 ~230 KB 磁盘、0 token）。
- `keys` 是确定性关键词（ASCII 词 + 中文二元组，取前 8 个），只是索引标签，不是语义理解；检索仍是关键词打分，不是向量。
- GC 按「冷优先 + 最近触碰旧→新」删，不按文件大小；一张 50 MB 的图和一张 190 字节的小图权重一样。
- 热区 / 原图上限是 CLI 参数，记在 `state.album`；`verify` 按 state 里记的这两个数查超限，不读当前 CLI 参数。
- 表转述（`source=table`）只有摘要这一句，回答不了摘要之外的细节（原图已删，这是取舍）；回看次数只记在热区记录里，冷/清理行的 `views` 不持久化（总数仍在 `totals.image_views`）。

## v1.7 图库分类分区：先看分类目录，一次只读一类，防「一次读取就是大爆炸」

一句话：**语义表按 `cat` 分类、每类一个分区文件 `<run>/album/<cat>.tsv`，外加一个每类一行的索引 `_index.tsv`；
`image_find` 先 `mode=cats` 只取目录（每类一行），再 `cat=<类>` 只打开那一类去查；一次读取最多是一类，不会把整库拖进上下文。**

| 环节 | 做法 | 怎么验 |
|---|---|---|
| 分类 `cat` | 每张图一行带 `cat`：附件显式给 `cat` 优先；否则按确定性规则（顺序先命中先得）`值班 / 告警 / 发布 / 监控 / 其他`；名字合法化（`[^\w-]` 去掉、≤12 字、空→其他） | `tests_image_cats.py` 规则 8 断言；`runs/catsdemo` 3 类分布 |
| 物理分区 | `album/<cat>.tsv`（11 列：`w no id sha blob turn touch state cat keys summary`，每类自己的追加日志）+ `album/_index.tsv`（`cat rows hot cold purged last_turn top_keys`，每类一行） | 12 张 4 类 → 4 个分区文件 + 索引 4 行，每区只有本类；目录索引 178 字节 |
| 写入/压实 | 每轮只往受影响类别的分区追加该图行（O(1)/轮）；单类数据行 > max(50, 2×该类有效行) 只重写这一类；索引每轮原子重写（行数=类数） | `tests_image_table.py` 80 轮压实仍过；`tests_image_cats.py` 分区/索引一致 |
| 分类目录块 | `image_find` 带 `mode: "cats"`（或 `query: "*"`）：只读 `_index.tsv`，每类一行 `- [发布] 50张 h27 c13 p10 t120 · 标签…`，块 ≤ `--album-cat-max-tokens`（120）、最多 `--album-cat-max-rows`（8）类，其余 `…余下 k 类`；不读分区、不展开图片、不出现 `att://` | `runs/catsdemo` T121：3 类列表 99/120 tokens，`rows_scanned=0`；12 类场景只列 4 类 + 余下 8 类 |
| 按类检索 | `image_find` 带 `cat: "<类>"`（+ `query`）：**只打开该类分区**（`read_album_cat`），命中块 ≤160 tokens；事件 `rows_scanned` 记实际扫的行数（该类的），其它类的文件不碰 | `catsdemo` T122 值班扫 45/120、T123 发布扫 50/120；测试：跨类同词 `alpha`，带 `cat=值班` 只命中值班 |
| 按类列最近 | `cat` 给了、没给 `query`：按 `(touch, no)` 新→旧列该类 top-k | `catsdemo` T124（告警 25 行里列 2 条 124/160）；测试：编号严格降序且全属该类 |
| 全库检索（兼容） | 不带 `cat`：照旧全库关键词检索；命中跨类时尽量附一行 `分布：发布 30 · 值班 10 · 告警 5（可带 cat 只看一类）`（加分布后连一条命中也放不下就不加，不挤占命中） | `catsdemo` T125：141/160 tokens，分布含 3 类 |
| 旧表迁移 | v1.6 单表 `album.tsv`（10 列）续跑 → 启动时读旧表（cat 现算），flush 时写成分区，旧文件改名 `album_legacy.tsv` 留存；v1.5 state-only 仍可迁 | `tests_image_cats.py`：v1.6 10 列单表续跑 2 轮后 8 张编号连续、`album_legacy.tsv` 在、verify 过 |
| verify 加查 | 每行有 cat；索引类别集合 = 行类别集合；每类 rows/hot/cold/purged 与分区一致；分区里的行都属于该 cat；带 cat 的检索命中同 cat；目录块 ≤ 上限 | `tests_image_cats.py`：改索引行数 / 删分区 / 塞入他类行 都被 verify 抓到；旧 run 仍 11/11 |

**`runs/catsdemo`（127 轮，cap 800，mock，默认 hot 64 / keep 96）**：120 张入表 → 3 类：发布 50 / 值班 45 / 告警 25（hot 64 / cold 32 / purged 24）；
`album/` 3 个分区 + 索引共 48.4 KB（索引 178 B；数据行 200）；state.json 77.9 KB（`images` 29.0 KB）；
折叠 246 条 / 38 次压缩事件；最大 `sent` 671 / `limit` 727；T121 目录（99/120 tokens，3 类都列出）、T122 值班检索（159/160，扫 45 行）、
T123 发布检索（156/160，扫 50 行）、T124 告警最近（124/160，扫 25 行）、T125 全库检索（141/160，分布 3 类）、T126 回看 `img-97`（原图）。

### 边界（v1.7）

- `cat` 是确定性关键词规则，不是语义聚类：一条摘要同时命中多个类别时按规则顺序取第一个；分类错了不会自动纠正（但只是分区/目录标签，检索仍可在全库做）。
- 全库检索（不带 cat）仍会扫全部行（磁盘上合并内存表）；要"只读一类"得由模型先调目录、再带 `cat` 调。
- 分区后单类压实阈值是 max(50, 2×该类有效行)：类很多时每个小类各有一份 ≤50 行的日志尾巴；总量仍是 O(N)。
- 目录块默认 120 tokens / 8 类，类多时看不全（看 `…余下 k 类` 计数 + 增大 `--album-cat-max-tokens` / `--album-cat-max-rows` 再取）。
- 分类名就是文件名（已做 `[^\w-]` 清洗），不支持嵌套分类/层级。

## v1.8 provider 预设（OpenAI / Anthropic）+ 归档模式（2026-12-29）

- **provider 预设改为 `mock / openai / anthropic`**（原 `mimo` 退役）：
  - `openai`：Chat Completions，任选兼容端点改 `OPENAI_BASE_URL`；请求体默认 `max_tokens` + `temperature=0`。
  - `anthropic`：Messages API（`POST {base}/v1/messages`，`x-api-key` + `anthropic-version: 2023-06-01`）；system 单列不混进 messages；
    vision 用 `{"type":"image","source":{"type":"base64",...}}`；usage 归一：`prompt_tokens = input_tokens + cache_read + cache_creation`，
    `cached` 取 `cache_read_input_tokens`（无则 MISSING），`cached_field` 记 `cache_read_input_tokens`。
  - 平台字段差异用环境变量：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`、`GSA_DISABLE_THINKING=1`；不再为每家写死预设。
- **图库原图可归档**：`--album-purge-mode archive`（默认 `delete`）：超出 `--album-keep-blobs` 的旧图从 `images/blobs/` 移到
  `images/archive/`（不删）；表行仍标 `purged`（不在原图缓存）；`image_probe` 能读归档（`source=original`）；`export` 打包 archive；
  `verify` 在 archive 模式查归档文件在盘。
- 单测：`tests_p0` 74 条（新增 OpenAI/Anthropic payload、vision block、usage 归一、cache MISSING 断言）；`tests_image_table` 12 条；
  `tests_cli` 续跑用例加断言“恢复后首轮 `ab_continuity=extend`、`prefix_hash` 与上轮一致”。
- 9 个**有状态** run 复验 `verify 11/11`（albumdemo / gcdemo 保留为 v1.5/v1.6 历史快照，走兼容路径；其余用 v1.8 重跑）；`strict350` 第 1 轮即停、无 `state.json`，不计入 verify。
- **审阅修订（2026-12-29 二审）**：`R_t` 以 `R_TAIL_EST=0` 显式计入 `sent_now/plan_fold/Guard`（接工具后须改 real 估算）；视觉摘要 / probe 若走真实视觉模型，是独立请求，图片字节与 usage 单记 `events.vision` / `state.totals.vision_*`，不混入主对话 cap；金丝雀查询轮错开埋点轮（T110/T310，重新生成 `tasks.jsonl` 与 `canary.json`，`tasks_sha256=e043393038d92a11…`）。

## 事件字段（events.jsonl 每行，v1.7+）

| 字段 | 含义 |
|---|---|
| `sent_tokens` / `sent_est` | **发送前本地估算**（≤ `limit`） |
| `cap` / `limit` | 硬上限 / 本地估算上限（= `cap / max(1+margin, calib_ratio)`） |
| `api_prompt_tokens` | API 返回的 `prompt_tokens`；mock 下为 `null`（MISSING） |
| `deviation_tokens` / `deviation_pct` | 真实 − 估算；mock 为 `null` |
| `cap_exceeded_by_real_usage` | 真实 `prompt_tokens > cap` 时为 true（必须当事故记） |
| `cached_tokens` / `cached_field` | 只取 API 字段；无字段写 `null`（MISSING）；`cached_field` 记命中哪条映射 |
| `cache_fields_seen` | usage 里所有含 cache 的键（字段名没对上时排查用） |
| `folds` / `fold_trigger` | 本轮折叠条数 / `cap_hard` \| `econ_gate` \| `below_gate` \| `none` |
| `state_card_tokens` / `b_tokens` / `card_overflow` | 卡与 B 的估算，卡是否超硬上限 |
| `degraded` / `cap_escalated` / `cap_before` | Guard 降级路径与升级记账 |
| `ab_continuity` / `ab_bytes` | A+B 字节前缀连续性（`first/same/extend/rebuild`；拒发轮为 `-`，如 strict350 第 1 轮）与字节数 |
| `retries` / `failed_attempts` | 重试次数 / 失败请求数（**未纳入预算**，报告单列） |
| `calib_max_ratio` / `calib_samples` | 当前生效比率与已积累样本数（<10 时按 1.0） |
| `recall` | `called`、`allowed_tokens`、`injected[{id,pointer,chars,snippet}]`、`missed`、`skipped_budget`、`skipped_in_card`（已在状态卡、不重复注入）、`injected_tokens`、`untrusted_marked` |
| `probe` | 每个靶子（金丝雀 id 或冷日志 needle）：`in_state_card / in_recent_b / in_cold / recalled / recall_pointer / in_answer`；`recalled` 只表示「在 `recall.injected` 里且答案含事实」，**不算回查命中**——已在卡内的金丝雀不再注入（`recall.skipped_in_card`，`recalled=false`），回查命中须叠加 `in_state_card=false` |
| `usage_source` | `simulated`（mock）/ `api_usage`（真实） |
| `tokenizer` | `char` 或 `tiktoken:cl100k_base` |
| `card_unanchored` | 本轮事件落盘时状态卡里未锚定行数（应恒 0） |
| `images` | `ingested[{id,no,sha,bytes,summary_tokens,summary_source,dedup,set_id,state,cat}]`、`viewed[{id,ok,source,tokens,view_index}]` 或 `{id,ok:false,reason[,attempt]}`、`sets[{id,members,shown,pointer_only,omitted,tokens,chars,turn,cap,max_items}]`、`bytes_sent`（**主对话文本请求**携带的原图字节，恒 0）、`evicted`（本轮热区转冷的 id，v1.6）、`gc={purged,freed_bytes}`（本轮删掉的原图，v1.6，没删为 `null`）、`album{mode,cat,query,total,hits,shown,omitted,tokens,cap,max_hits,allowed_tokens,missed,reason,cats,cats_total,max_rows,rows_scanned,rows_in_cat,dist}`（仅 `image_find` 轮；`mode` = `cats` / `cat_search` / `cat_list` / `search`，`dist` 为全库检索的按类命中分布） |
| `vision` | 本轮独立视觉调用账（**成功**调用）：`calls`、`image_bytes`、`prompt_tokens`、`completion_tokens`、`total_tokens`；mock 下全 0（读 fixture）；**不混入主对话 usage / cap**，累计在 `state.totals.vision_*` |
| 计数口径 | `totals.image_views` = **发起回看次数**（含失败尝试）；`vision.calls` = **成功调用视觉模型次数**；真实模式下失败尝试会出现 `image_views > vision.calls`，这是预期、不是账本矛盾（失败原因记 `images.viewed[].reason`，占用名额记 `attempt`） |
| `image_probe` | 仅 `image_probe` 轮：`image_id`、`viewed`、`source`（`original` / `table` / `null`）、`detail_hit`（仅原图细读时校验，表转述为 `null`） |
| `image_find` | 仅 `image_find` 轮：同 `images.album`（`mode`、`cat`、`query`、`total`、`hits[{id,no,score,tokens}]`、`cats[{cat,rows,hot,cold,purged,last_turn}]`、`cats_total`、`shown`、`omitted`、`tokens`、`cap`、`max_hits`、`missed`、`reason`、`rows_scanned`、`dist`） |

## 本轮结果（全部 mock / simulated）

| 运行 | 轮数 | cap | 折叠条 / 压缩事件 | AB extend / rebuild | 超限 | 说明 |
|---|---|---|---|---|---|---|
| smoke10 | 10 | 800 | 0 / 0 | 9 / 0 | 0 | 10 轮不触发压缩 |
| tight500 | 10 | 500 | 11 / 1 | 8 / 1 | 0 | 第 10 轮金丝雀已在卡内，跳过注入（`recall.skipped_in_card`） |
| t50 | 50 | 800 | 85 / 8 | 41 / 8 | 0 | 5 次 `econ_gate` + 3 次 `cap_hard` |
| t1000 | 1000 | 800 | 1994 / 379 | 620 / 375 | 0 | 每 100 轮 prompt ≈ 44–53k；T10/110/310/600/1000 金丝雀已在卡内，跳过注入（`recall.skipped_in_card`），T450/700/850/950 冷日志 probe 各注入 1 条（4/4 命中）；0 次 cap 升级；最大 sent 694/727 |
| strict350 | 0 | 350 | — | — | — | `--degrade stop` 判 `cap_too_tight_for_compaction`，`need_cap=377`；报告「Guard 拦截：1」= 这次停发 |
| imgdemo | 9 | 800 | 0 / 0 | 8 / 0 | 0 | 2 张图摘要入上下文；T4/T7 各回看原图 1 次（细读不写回）；T8 同图去重 |
| setdemo | 5 | 800 | 0 / 0 | 4 / 0 | 0 | T1 一次 3 张 → `set-1` 130/200 tokens（3 张全展开）；T3/T4 各回看原图 1 次 |
| albumdemo | 126 | 800 | 246 / 37 | 88 / 37 | 0 | v1.5 快照（无 album 分区，verify 走兼容路径）：120 张入图库（不占上下文）；4 次检索命中 1/1/2 条 + 1 次查不到；T125 回看 `img-97` 1 次；卡片 0 条 `att://`；最大 sent 698/727 |
| gcdemo | 127 | 800 | 244 / 37 | 89 / 37 | 0 | v1.6 快照（旧单表 `album.tsv`）：表 120 行，热区 64 / 冷 32 / purged 24；检索同上；T125 原图回看（56 tokens）、T127 已 GC 的 `img-1` 走表转述（120/200 tokens）；状态卡 0 条 `att://`；最大 sent 714/727 |
| catsdemo | 127 | 800 | 246 / 38 | 88 / 38 | 0 | v1.7：3 类分区（发布 50 / 值班 45 / 告警 25）；T121 目录 99/120、T122 类内 159/160（扫 45 行）、T123 类内 156/160（扫 50 行）、T124 类内列表 124/160、T125 全库 141/160（分布 3 类）；T126 回看 `img-97` |

`tests_p0.py`：**74 条全过**（v1.1 原有的卡预算 / 优先级 / 对账 / 标定门槛与滚动窗口 / 缓存字段 5 种映射 /
升级硬顶 / 布局与 AB 连续性 / 回查上限与 untrusted 标记 / 折叠水位 / 经济学门禁，+ v1.2 的锚定 5 条 /
恢复 4 条 / 分词器 3 条 / 冷 probe 数据 1 条 / v1.8 provider 6 条 / R_t 与视觉独立账 5 条）。
`tests_cli.py`：8 条全过（含 `cli verify` 现在 13 条检查；金丝雀已在卡内时不重复注入 1 条）。
`tests_image.py`：**11 条全过**（摘要入 history、原图不进；只在 probe 回看且细读不写回；同 sha 去重；回看次数/单次 token 硬限；
未知图拒绝；摘要截断不超限；verify 11 条；纯文本 run 仍 11 条；导出带 blob）。
`tests_image_set.py`：**8 条全过**（多图成集一块；20 张图 150 tokens 硬上限；30 张图不升级/不 blocked；
未展开成员仍可回看；`--image-set-max-tokens 0` 无文字块；同轮去重只算一个成员；单图兼容 v1.3；verify 与导出导入）。
`tests_image_album.py`：**9 条全过**（120 张图编号连续 + 表 120 行 / 热区 64 条 / 原图 96 张 + 上下文不被撑大；`AB-097` / `#42` 精确命中；
检索块 ≤ 预算且 ≤ top-k；检索块不进 history/cold 的用户侧；查不到 / 预算 0；find → probe 打通；同图重传只占一个编号；
verify 抓编号断档与检索块泄漏；导出导入带图库）。
`tests_image_table.py`：**12 条全过**（120 张默认上限 hot 64 / keep 96 / purged 24 且 state 热区序列化 < 40 KB；表行 10 列与状态分布；
热区挤出后仍可检索、冷图回看仍读原图；GC 后 purged 行标 `(t轮·仅表)` 不给 `att://`；已 GC 的 `image_probe` 走表转述且不写 history/cold/卡；
重传补回原图同编号；两段续跑；v1.5 state-only 迁移；verify 抓表缺行 / 热区上限 / 原图被删；80 轮 journal 压实；30→90 张热区负载不变；archive 模式移入 `images/archive/` 不删且回看可读归档）。
`tests_image_cats.py`：**10 条全过**（分类规则与显式 cat/清洗；12 张 4 类的分区文件+索引+state 统计一致；目录块 ≤120 且不扫分区/不进 history/cold/卡；
跨类同词带 cat 只命中本类且 `rows_scanned`=本类张数；cat 无 query 列最近 top-k 且降序；全库检索附分布；12 类只列 4 类 + 余下计数；
v1.6 10 列单表迁移；verify 抓索引行数/缺分区/串类；导出导入带分区）。

> **mock 只证明管道与数据格式**：usage 是估算、`cached` 与 `api_prompt_tokens` 为 MISSING，
> 表里所有数字均为 `simulated`，**不构成"真实 API 千轮证明"，也不构成"高缓存已证明"**。
> 真实结论只看 `--provider openai` 或 `--provider anthropic` 跑出的 `usage_source=api_usage`。

## provider：openai / anthropic（v1.8）

`--provider openai` 是“按 OpenAI Chat Completions 协议发请求”，不是“只能调 OpenAI”；任何兼容端点都行：

| 变量 | 默认 | 说明 |
|---|---|---|
| `OPENAI_API_KEY` | — | 必填（真实模式） |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | 兼容端点改这里（DeepSeek / 硅基流动 / 百炼 / 智谱 / OpenRouter / MiMo 等） |
| `OPENAI_MODEL` | `gpt-4o-mini` | 模型名 |

`--provider anthropic` 走 Anthropic Messages API：

| 变量 | 默认 | 说明 |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | 必填；放在 `x-api-key` 头 |
| `ANTHROPIC_BASE_URL` | `https://api.anthropic.com` | 适配代理时改这里 |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-5` | 模型名 |

要点：
- 请求：`POST {base}/v1/messages`，头 `x-api-key`、`anthropic-version: 2023-06-01`、`content-type: application/json`；system 单列成 `system` 数组，不进 messages；尾部 user 消息 = `D + C（状态卡）`。
- usage 归一：`prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens`；`completion_tokens = output_tokens`；
  `cached` 取 `cache_read_input_tokens`（无该字段记 MISSING，不造 0）；`cached_field` 记 `cache_read_input_tokens`。
- 兼容平台差异用环境变量：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`（把请求体里的 `max_tokens` 改名）、`GSA_DISABLE_THINKING=1`（加 `thinking:{"type":"disabled"}`）。原 MiMo 预设退役后以此方式接入。
- `cached` 候选字段映射保留 5 种：`prompt_tokens_details.cached_tokens` / `input_tokens_details.cached_tokens` / `prompt_cache_hit_tokens` / `cache_read_input_tokens` / `cached_tokens`。

```bash
# OpenAI 兼容端点（示例：DeepSeek）
export OPENAI_API_KEY=sk-xxx
export OPENAI_BASE_URL=https://api.deepseek.com/v1
export OPENAI_MODEL=deepseek-chat
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
  --provider openai --budget-tokens 300000 --degrade stop

# Anthropic
export ANTHROPIC_API_KEY=sk-ant-xxx
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50_anthropic \
  --provider anthropic --budget-tokens 300000 --degrade stop
```

真实 provider 的 `cached_tokens` 必须非 MISSING（0 也算值）；缺字段看事件里的 `usage_keys` / `cache_fields_seen` 再补映射。

## P0 状态

| P0 | 状态 | 做法 | 怎么验 |
|---|---|---|---|
| 1 经济学门禁 + 状态卡硬预算 | 已修 | soft/low 双水位；`(H−L)·d·R > H·coeff` 才主动压；卡硬上限 + 优先级裁剪；`cap_too_tight_for_compaction` | `tests_p0.py`；tight500 / strict350 |
| 2 真实 usage 对账 | 已修（待真实数据） | `sent` 只作发送前估算；记 `api_prompt_tokens`/偏差；`cap_exceeded_by_real_usage`；标定需 ≥10 样本 + 滚动窗口；cached 多映射 | `tests_p0.py`；需 real50 产出真实偏差 |
| 3 冷日志最小回查 | 已修 | probe 轮按金丝雀检索 cold，片段 ≤500 tokens 且 ≤ 本轮余量，包 `<retrieved_log>` 标 untrusted，不写回 B | tight500 / t1000 的 probe 表 |
| 4 Guard 降级出口 | 已修 | `trim_card → escalate_cap（受 max-escalations 与 cap_hard_max 双顶）→ stop`；prefix 变化直接 fail-closed | strict350；`tests_p0.py` 升级硬顶 3 条 |

## 剩余 Known Bugs（不阻塞 real50）

1. **probe 作答未自动评分**：只记 `in_answer`（事实串是否出现在回复里），"答非所问 / 编造"仍需人工看 `answer_excerpt`。
2. **mock 不模拟缓存**：`cached_tokens` 恒 MISSING，缓存命中只能在 real50 里看。
3. **重试/失败请求未入预算**：只记次数；若供应商计费，实际成本会高于报告累计值（报告已单列提示）。
4. **工具尾 R 未实现**：当前任务无工具调用；接工具时 R 必须放 D 之后、不写回 B。
5. **锚定只覆盖"入卡"**：拒入逻辑已就位（`admit_card_line`），但当前 harness 没有"模型提案改卡"的输入通道，
   所以 `card_rejected` 在 mock 里恒 0——接真实模型后若有"模型建议写卡"的路径，要走同一个函数。
6. **单写锁不防多进程"读-改-写"竞争**：锁只挡并发写者；没做乐观版本号（state.version）。当前单进程顺序跑够用。
7. **图片：真实视觉分支未验**：`call_vision()` 的请求构造与降级路径已写、独立账字段（`vision` / `totals.vision_*`）已加，已用本地假 HTTP 服务实测请求构造、usage 与异常降级；真实视觉模型输出质量仍需真实 key；mock 的摘要是 fixture，不代表视觉模型效果。
8. **图片：细读不缓存、摘要进 history 后不随原图更新**：同一张图每次 `image_probe` 都重新细读（受 `--image-max-views` 约束）；
   摘要错字会跟着文字进 B（与有损摘要同性质）。另：原图回看**发起即占次数帽**（`image_views` 先 +1，失败尝试也计数，不再绕过 `--image-max-views`）；视觉调用异常时不计 `vision` 账（失败请求未纳入预算，见第 3 条）。
9. **图片集：只按同一轮合并；未展开成员只有 id+指针**：跨轮累计的图不会自动归成同一集；被 `omitted` 的图在上下文里没有摘要文本，
   模型要知道内容得在 `image_probe` 轮回看（受 `--image-max-views` 约束）。
10. **图片库：关键词检索不是语义检索**：只按摘要/标签/编号的关键词命中打分，不给向量、不做同义改写；
    top-k（默认 5）之外的命中不会出现；要精确找图得给编号串或 `#序号`。
11. **图库表只增不删 + 只有摘要**：`album/<cat>.tsv` 一图一行、没有删图 / "忘掉某张图"的接口（原图可 `archive` 归档、但表行仍保留；图多了磁盘文件线性涨，但很小、不进上下文）；
    表转述（`source=table`）只有一句摘要，答不了摘要之外的细节；GC 不按文件大小；冷/清理行的 `views` 不持久化。
12. **分类是规则不是语义**：`cat` 按关键词先命中先得（值班/告警/发布/监控/其他），可能把同一摘要分到你不想要的类；
    全库检索（不带 cat）仍扫全部行；目录块默认 120 tokens / 8 类，类多时看不全；分类名即文件名，不支持层级。
13. **归档模式默认关闭，且不解压缩**：`--album-purge-mode` 默认仍是 `delete`（旧行为）；开 `archive` 只是把原图移到
    `images/archive/`，磁盘仍随原图总数增长（没有配额/压缩归档/跨 run 去重）；旧 run 的 `state.album.purge_mode` 缺失时按 delete 校验。

## real50 准备清单（按顺序勾）

口径细则见 `docs/THOUSAND_TURN_PROTOCOL.md` A.7。预注册方案（三组对照、硬指标、通过门槛）见 [`../docs/REAL50_PREREG.md`](../docs/REAL50_PREREG.md)。

- [ ] 固定 `OPENAI_MODEL` / 温度（harness 写死 0）/ provider / 价目表，中途不换
- [ ] 固定参数：`--provider openai` 或 `--provider anthropic`、`--cap 8000`、`--budget-tokens 300000`、`--degrade stop`，输出到 `runs/real50`（与 mock 目录分开）。**`--budget-tokens` 仅约束主对话成功响应 usage（不含视觉调用）**；视觉调用单列 `vision{}` / `totals.vision_*`，次数帽 = 每张新图摘要 1 次 + 整 run 细读 ≤ `--image-max-views`（默认 8），真实总账 = 主对话 + 视觉，报告分列求和（`--vision-budget-tokens` 未实现）
- [ ] 跑前 `python3 tests_p0.py`、`tests_cli.py`、`tests_image.py`、`tests_image_set.py`、`tests_image_album.py`、`tests_image_table.py`、`tests_image_cats.py` 全绿；报告里记 `harness.py` sha256
- [ ] 跑完看五列：`sent_tokens ≤ limit`（与 `api_prompt_tokens` 对账）、`deviation_pct` 分布（**T1–T10 标定前 `calib=1.0` 单独一组，有低估风险；T11+ 另一组**）、`cached_tokens` 非 MISSING 且记录 `cached_field`、`cap_exceeded_by_real_usage=0`、`ab_continuity` 的 `rebuild` 是否只出现在压缩轮
- [ ] 若 `deviation` 大：看 `calib_samples` 是否到 10、`cached_field` 是否命中；若 `cached` 长期 0：先查布局（rebuild 次数）与缓存 TTL（`ts_start` 间隔），再看字段映射
- [ ] 连续跑，`ts_start` 间隔不要跨过缓存 TTL
- [ ] **回查真假分开记**：只有 `recall.injected` 非空 + `pointer` 以 `cold://` 开头 + `probe.in_state_card == false` + `in_answer == true` 才记真回查；`in_state_card == true` 答对只算状态卡命中。cap 8000 跑 50 轮若未触发压缩，`recall.injected` 为空是预期，报告写「未验证」而不是成功/失败
- [ ] **失败请求与视觉口径**：`--budget-tokens` 只覆盖**主对话**成功响应 usage，不是财务硬上限；报告里的「失败/重试请求 N 次（未纳入预算）」必须保留，供应商计费时用账单补记或写明未计入；视觉调用另记 `totals.vision_*`，报告需给出主对话 + 视觉的合计 token 与费用（若本场没有图，`vision.calls=0` 也要写明）
- [ ] probe 轮人工复核 `answer_excerpt`：答对 / 说查不到 / 编造
- [ ] 只有 200/1000 才做回查收益证明：先补「状态卡里没有、只在冷日志里的旧路径/旧命令」细节 probe，并加 `--recall-max-tokens 0` 消融对照（开注入答对 + 关注入答不出）

跑完后拆标定窗口的速查（按 `events.jsonl`）：

```bash
python3 - <<'PY'
import json, statistics as st
evs=[json.loads(l) for l in open('runs/real50/events.jsonl',encoding='utf-8')]
evs=[e for e in evs if e.get('usage_source')=='api_usage']  # mock 的 calib_samples 恒 0，别拿来分组
print('real events:', len(evs))
# 事件里的 calib_samples 是“响应后”的样本数；请求时样本数 = 该值-1，
# 所以 T1-T10 的请求都按 1.0 放行（样本数 <= 10 归入标定前）。
for name,sub in [('T1-T10 标定前',[e for e in evs if (e.get('calib_samples') or 0) <= 10]),
                 ('T11+ 标定后',[e for e in evs if (e.get('calib_samples') or 0) > 10])]:
    d=[e['deviation_pct'] for e in sub if e.get('deviation_pct') is not None]
    print(name, 'n=',len(sub), 'dev% median=', st.median(d) if d else 'MISSING',
          'max=', max(d) if d else 'MISSING',
          'real_over=', sum(1 for e in sub if e.get('cap_exceeded_by_real_usage')))
PY
```
