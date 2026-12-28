# experiments — 千轮实验最小版（Phase 0，harness v1.6）

对应协议：[../docs/THOUSAND_TURN_PROTOCOL.md](../docs/THOUSAND_TURN_PROTOCOL.md)（含 **附录 A**：v1.1 补丁；**A.6**：v1.1.1 细目；**A.8**：v1.2 四件；**A.10**：v1.3 图片；**A.11**：v1.4 图片集；**A.12**：v1.5 图片库；**A.13**：v1.6 图库有界 + 语义表）

## 文件

| 文件 | 作用 |
|---|---|
| `gen_tasks.py` | 生成 1000 轮单一长期项目任务（服务器迁移台账）+ 5 条金丝雀 + 查询轮次，确定性可复现 |
| `harness.py` | 最小出口治理：A 前缀冻结 / B 只追加 / C 在尾部 + 经济学门禁 + 真实 usage 对账 + 冷日志回查 + 降级阶梯 + 断点续跑 + 预算硬帽 |
| `tests_p0.py` | P0 与 v1.1.1 细目的确定性单测（**52 条**，不调 API） |
| `cli.py` | **第一版 CLI 入口（`gsa run/status/verify/export/import`）**，见下节 |
| `tests_cli.py` | CLI 的确定性单测（6 条，全 mock） |
| `gen_image_tasks.py` | 生成图片场景任务（单图 9 轮 + 图片集 5 轮）+ 三张示意图（`data/images/`），与 1000 轮主任务集分开 |
| `tests_image.py` | v1.3 图片能力的确定性单测（**11 条**，全 mock） |
| `tests_image_set.py` | v1.4 图片集的确定性单测（**8 条**，全 mock） |
| `gen_album_tasks.py` | 生成长期图片库场景：默认 120 张图分 120 轮 + 4 次检索 + 1 次回看（`data/images/album/` 小图）；`--probe-purged` 末尾再加 1 轮对第 1 张（预期已 GC）的 `image_probe` |
| `tests_image_album.py` | v1.5 图片库的确定性单测（**9 条**，全 mock；临时目录里现造 100–120 张图） |
| `tests_image_table.py` | v1.6 图库有界 + 语义表的确定性单测（**11 条**，全 mock；热区/原图 GC、表转述、重传补回、续跑/迁移、journal 压实、verify 抓篡改） |
| `data/image_tasks.jsonl` | 图片场景 9 轮：2 次传图（含 1 次同图重复上传）+ 2 次原图细读（`image_probe`）+ 文本轮 |
| `data/image_set_tasks.jsonl` | 图片集场景 5 轮：1 轮一次传 3 张（`set-1`）+ 2 次原图细读（`image_probe`）+ 文本轮 |
| `data/images/` | 三张示意图（img1 监控面板 / img2 发布单 / img3 值班表），sha256 与摘要账本对应 |
| `data/album_tasks.jsonl` | 图片库场景 126 轮：120 轮各传 1 张 + 4 次 `image_find`（编号 / `#序号` / 关键词多命中 / 查不到）+ 1 次 `image_probe` |
| `data/album_gc_tasks.jsonl` | v1.6 场景 127 轮：同上 + T127 对第 1 张（已 GC，只有语义表）`image_probe` → 按表转述 |
| `data/images/album/` | 120 张纯色小图（`p001.png..p120.png`，各约 190 字节，sha256 互不相同） |
| `data/tasks.jsonl` | 1000 轮任务（sha256 见 `data/canary.json`） |
| `data/canary.json` | 金丝雀埋点 / 查询表 |
| `runs/smoke10/` | 10 轮冒烟（cap=800）：0 折叠、AB 全 extend |
| `runs/tight500/` | 10 轮紧 cap（cap=500）：2 次压缩事件、probe 回查注入 1 条 |
| `runs/t50/` | 50 轮（cap=800）：5 次 econ_gate + 3 次 cap_hard，rebuild=8 |
| `runs/t1000/` | 1000 轮（cap=800）：每 100 轮成本平稳，293 次压缩事件 = 293 次 rebuild，0 次 cap 升级 |
| `runs/strict350/` | `--degrade stop` + cap=350：第 1 轮判 `cap_too_tight_for_compaction` 并停止 |
| `runs/imgdemo/` | 图片场景 9 轮：2 张图摘要入上下文、原图回看 2 次（各 1 次）、同图去重 1 次 |
| `runs/setdemo/` | 图片集场景 5 轮：T1 一次 3 张 → `set-1` 一块 130/200 tokens；T3/T4 各回看 1 张 |
| `runs/albumdemo/` | 图片库场景 126 轮（v1.5 快照，无 album.tsv）：120 张入图库（不占上下文）、4 次检索（命中 1/1/2 条 + 1 次查不到）、1 次回看原图 |
| `runs/gcdemo/` | v1.6 场景 127 轮：120 张入语义表（120 行）→ 热区 64 条 / 冷 32 / 清原图 24；T127 回看 `img-1` 走表转述 |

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
`--album-hot-max`（64，state 热区条数）、`--album-keep-blobs`（96，原图缓存张数）、`--image-sets-keep`（64，图集记录环形保留数）。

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
- `verify` 对 `events.jsonl` + `state.json` 做 11 条一致性检查：events 条数 = turn_done、turn 连续、
  conversation_id 一致、`sent_tokens ≤ limit`、`rebuild` 只在压缩轮、`cap_exceeded_by_real_usage=0`、
  真实 provider 的 `cached_tokens` 非 MISSING、AB 记账齐全、状态卡锚定、图片（摘要在账 / 原图未进 history / 图片集 tokens ≤ 上限且成员在账）、
  图片库（`album.tsv` 编号连续 / 热区 ⊆ 表且编号一致 / hot+cold 原图在盘、purged 原图不在盘 / 热区与原图不超上限 / 检索命中都在表、块 ≤ 上限且不超 top-k、检索块没写进 history）。
  旧 run 没有 `album.tsv` 时退回 `state.images` 校验，历史快照仍 11/11。全过退出 0，否则 1。
- `export` 产出 zip：`manifest.json`（`magic: gsa-state/1`、harness sha、turn_done、每个文件 sha256）
  + `state.json` / `cold.jsonl` / `events.jsonl` / `report.md`（有图时连 `album.tsv` 与 `images/blobs/*` 一起打包）；`import` 逐个校验 sha256，目标已有
  `state.json` 时默认拒绝（`--force` 才覆盖），恢复后 `run` 可从下一轮续跑（不重复已做轮次）。
- 单测：`python3 tests_cli.py`（6 条，全 mock）。

## v1.2 四件（无 key 也能落地，已进代码 + 单测）

| # | 能力 | 做法 | 怎么验 |
|---|---|---|---|
| 1 | 状态卡锚定 | 每条入卡行登记 `fact_id` + `evidence_hash`（= 被折叠原文 / 种子原话的 sha256[:12]），锚点只能指向 `state.evidence` 账本里真实出现过的消息 hash；证据不在账 → 拒入（`totals.card_rejected`）；`verify_card()` 查未锚定行（折叠摘要行除外） | `tests_p0.py` 锚定 5 条；`cli verify` 第 9 条 |
| 2 | 单写队列 + 崩溃恢复 | 一个 run 目录一把 `write.lock`（pid 写在里面，死锁自动清）；写序 cold → events → state（`state.json` 原子替换 = 提交点）；启动时 `Writer.recover()` 丢掉 `turn > state.turn_done` 的未提交行和半截行，记 `recovery.jsonl` | `tests_p0.py` 恢复 4 条 |
| 3 | 真分词器 | `--tokenizer tiktoken` 用 cl100k_base 编码算 `est()`；默认 `char` 保持与历史快照数字一致；`auto` = 装了就用 | `tests_p0.py` 3 条（没装 tiktoken 自动 SKIP） |
| 4 | 冷日志专属 probe | `data/tasks.jsonl` 在 T450/T700/T850/T950 问一条**早被折叠、只在 cold.jsonl 里**的旧台账编号（`ngx-33` / `cert-55` / `mon-77` / `ngx-123`）；与"卡里也有"的金丝雀分开记；`--recall-max-tokens 0` 当消融 | 见下：开注入 4/4 命中，关闭 0/4 |

**冷日志 probe 的消融（mock）**：`t1000`（开回查）4/4 `in_state_card=False, recalled=True, in_answer=True`；
`--recall-max-tokens 0` 重跑 4/4 `recalled=False, in_answer=False`。这才构成「回查有收益」的管道证据（仍是 simulated）。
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

未验（等有 key）：真实视觉模型的摘要质量与细读（`--provider openai|mimo` 的 vision 分支只写了请求构造，没跑过）；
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

**`runs/albumdemo`（126 轮，cap 800，mock）**：120 张图入图库（blob 合计 22.6 KB）；折叠 248 条 / 53 次压缩事件；最大 `sent` 711 / `limit` 727；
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

## 事件字段（events.jsonl 每行，v1.6）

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
| `ab_continuity` / `ab_bytes` | A+B 字节前缀连续性（`first/same/extend/rebuild`）与字节数 |
| `retries` / `failed_attempts` | 重试次数 / 失败请求数（**未纳入预算**，报告单列） |
| `calib_max_ratio` / `calib_samples` | 当前生效比率与已积累样本数（<10 时按 1.0） |
| `recall` | `called`、`allowed_tokens`、`injected[{id,pointer,chars,snippet}]`、`missed`、`skipped_budget`、`injected_tokens`、`untrusted_marked` |
| `probe` | 每个靶子（金丝雀 id 或冷日志 needle）：`in_state_card / in_recent_b / in_cold / recalled / recall_pointer / in_answer` |
| `usage_source` | `simulated`（mock）/ `api_usage`（真实） |
| `tokenizer` | `char` 或 `tiktoken:cl100k_base` |
| `card_unanchored` | 本轮事件落盘时状态卡里未锚定行数（应恒 0） |
| `images` | `ingested[{id,no,sha,bytes,summary_tokens,summary_source,dedup,set_id,state}]`、`viewed[{id,ok,source,tokens,view_index}]` 或 `{id,ok:false,reason}`、`sets[{id,members,shown,pointer_only,omitted,tokens,chars,turn,cap,max_items}]`、`bytes_sent`（原图字节，恒 0）、`evicted`（本轮热区转冷的 id，v1.6）、`gc={purged,freed_bytes}`（本轮删掉的原图，v1.6，没删为 `null`）、`album{query,total,hits,shown,omitted,tokens,cap,max_hits,allowed_tokens,missed,reason}`（仅 `image_find` 轮） |
| `image_probe` | 仅 `image_probe` 轮：`image_id`、`viewed`、`source`（`original` / `table` / `null`）、`detail_hit`（仅原图细读时校验，表转述为 `null`） |
| `image_find` | 仅 `image_find` 轮：同 `images.album`（`query`、`total`、`hits[{id,no,score,tokens}]`、`shown`、`omitted`、`tokens`、`cap`、`max_hits`、`missed`、`reason`） |

## 本轮结果（全部 mock / simulated）

| 运行 | 轮数 | cap | 折叠条 / 压缩事件 | AB extend / rebuild | 超限 | 说明 |
|---|---|---|---|---|---|---|
| smoke10 | 10 | 800 | 0 / 0 | 9 / 0 | 0 | 10 轮不触发压缩 |
| tight500 | 10 | 500 | 18 / 2 | 7 / 2 | 0 | 第 10 轮 probe 注入 114 tokens（allowed 207），回查命中 |
| t50 | 50 | 800 | 89 / 8 | 41 / 8 | 0 | 5 次 `econ_gate` + 3 次 `cap_hard` |
| t1000 | 1000 | 800 | 1998 / 288 | 711 / 287 | 0 | 每 100 轮 prompt ≈ 44–48k，线性；T10/T600/T1000 金丝雀回查注入 1/4/5 条，T450/700/850/950 冷日志 probe 各注入 1 条（4/4 命中）；0 次 cap 升级 |
| strict350 | 0 | 350 | — | — | — | `--degrade stop` 判 `cap_too_tight_for_compaction`，`need_cap=377` |
| imgdemo | 9 | 800 | 0 / 0 | 8 / 0 | 0 | 2 张图摘要入上下文；T4/T7 各回看原图 1 次（细读不写回）；T8 同图去重 |
| setdemo | 5 | 800 | 0 / 0 | 4 / 0 | 0 | T1 一次 3 张 → `set-1` 130/200 tokens（3 张全展开）；T3/T4 各回看原图 1 次 |
| albumdemo | 126 | 800 | 248 / 53 | 72 / 53 | 0 | v1.5 快照：120 张入图库（不占上下文）；4 次检索命中 1/1/2 条 + 1 次查不到；T125 回看 `img-97` 1 次；卡片 0 条 `att://` |
| gcdemo | 127 | 800 | 244 / 37 | 90 / 37 | 0 | v1.6：表 120 行，热区 64 / 冷 32 / purged 24；检索同上；T125 原图回看（56 tokens）、T127 已 GC 的 `img-1` 走表转述（120/200 tokens）；状态卡 0 条 `att://` |

`tests_p0.py`：**52 条全过**（v1.1 原有的卡预算 / 优先级 / 对账 / 标定门槛与滚动窗口 / 缓存字段 5 种映射 /
升级硬顶 / 布局与 AB 连续性 / 回查上限与 untrusted 标记 / 折叠水位 / 经济学门禁，+ v1.2 的锚定 5 条 /
恢复 4 条 / 分词器 3 条 / 冷 probe 数据 1 条）。
`tests_cli.py`：6 条全过（含 `cli verify` 现在 11 条检查）。
`tests_image.py`：**11 条全过**（摘要入 history、原图不进；只在 probe 回看且细读不写回；同 sha 去重；回看次数/单次 token 硬限；
未知图拒绝；摘要截断不超限；verify 11 条；纯文本 run 仍 11 条；导出带 blob）。
`tests_image_set.py`：**8 条全过**（多图成集一块；20 张图 150 tokens 硬上限；30 张图不升级/不 blocked；
未展开成员仍可回看；`--image-set-max-tokens 0` 无文字块；同轮去重只算一个成员；单图兼容 v1.3；verify 与导出导入）。
`tests_image_album.py`：**9 条全过**（120 张图编号连续 + 表 120 行 / 热区 64 条 / 原图 96 张 + 上下文不被撑大；`AB-097` / `#42` 精确命中；
检索块 ≤ 预算且 ≤ top-k；检索块不进 history/cold 的用户侧；查不到 / 预算 0；find → probe 打通；同图重传只占一个编号；
verify 抓编号断档与检索块泄漏；导出导入带图库）。
`tests_image_table.py`：**11 条全过**（120 张默认上限 hot 64 / keep 96 / purged 24 且 state 热区序列化 < 40 KB；表行 10 列与状态分布；
热区挤出后仍可检索、冷图回看仍读原图；GC 后 purged 行标 `(t轮·仅表)` 不给 `att://`；已 GC 的 `image_probe` 走表转述且不写 history/cold/卡；
重传补回原图同编号；两段续跑；v1.5 state-only 迁移；verify 抓表缺行 / 热区上限 / 原图被删；80 轮 journal 压实；30→90 张热区负载不变）。

> **mock 只证明管道与数据格式**：usage 是估算、`cached` 与 `api_prompt_tokens` 为 MISSING，
> 表里所有数字均为 `simulated`，**不构成"真实 API 千轮证明"，也不构成"高缓存已证明"**。
> 真实结论只看 `--provider openai` 或 `--provider mimo` 跑出的 `usage_source=api_usage`。

## provider：openai / mimo（都走 OpenAI 兼容协议）

`--provider openai` 是"按 OpenAI 协议发请求"，不是"只能调 OpenAI"；任何 OpenAI 兼容端点都行。
`--provider mimo` 是同一协议下的小米 MiMo 预设（2026-12 核对官方文档）：

| 项 | MiMo 值 | 备注 |
|---|---|---|
| Base URL（默认） | `https://api.xiaomimimo.com/v1` | 设了 `OPENAI_BASE_URL` 以环境变量为准 |
| 模型（默认） | `mimo-v2.6-flash` | pro 更贵；`OPENAI_MODEL` 可覆盖 |
| Key | `OPENAI_API_KEY` | 控制台按量计费的 `sk-xxx`；`Authorization: Bearer` 官方支持 |
| 请求体 | `max_completion_tokens: 256` + `thinking: {"type":"disabled"}` | MiMo 不认 `max_tokens`；v2.6 默认开思考会**强制 temperature=1.0** 并输出 reasoning tokens，故显式关闭 |
| 缓存字段 | `usage.prompt_tokens_details.cached_tokens` | 与 OpenAI 同名，`extract_cached()` 第一个映射就命中 |

价目（2026-12 国内按量，元/百万 token）：v2.6-flash 输入未命中 1.00 / 命中 0.02 / 输出 2.00；
v2.6-pro 为 3.00 / 0.025 / 6.00。real50 用 flash 约几毛钱。

```bash
export OPENAI_API_KEY=sk-xxx        # MiMo 控制台 key
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50_mimo \
  --provider mimo --budget-tokens 300000 --degrade stop
```

注意：MiMo 的 v2.6 系列"思考模式不支持自定义 temperature"，已通过 `thinking.type=disabled` 关掉；
real50 报告里 `provider` 字段会写 `mimo`，`cached_tokens` 应非 0 且 `cached_field` 为
`prompt_tokens_details.cached_tokens`。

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
7. **图片：真实视觉分支未验**：`call_vision()` 的请求构造与降级路径已写，但没 key 没跑过；mock 的摘要是 fixture，不代表视觉模型效果。
8. **图片：细读不缓存、摘要进 history 后不随原图更新**：同一张图每次 `image_probe` 都重新细读（受 `--image-max-views` 约束）；
   摘要错字会跟着文字进 B（与有损摘要同性质）。
9. **图片集：只按同一轮合并；未展开成员只有 id+指针**：跨轮累计的图不会自动归成同一集；被 `omitted` 的图在上下文里没有摘要文本，
   模型要知道内容得在 `image_probe` 轮回看（受 `--image-max-views` 约束）。
10. **图片库：关键词检索不是语义检索**：只按摘要/标签/编号的关键词命中打分，不给向量、不做同义改写；
    top-k（默认 5）之外的命中不会出现；要精确找图得给编号串或 `#序号`。
11. **图库表只增不删 + 只有摘要**：`album.tsv` 一图一行、没有删图 / 归档 / "忘掉某张图"的接口（图多了表文件线性涨，但很小、不进上下文）；
    表转述（`source=table`）只有一句摘要，答不了摘要之外的细节；GC 不按文件大小；冷/清理行的 `views` 不持久化。

## real50 准备清单（按顺序勾）

口径细则见 `docs/THOUSAND_TURN_PROTOCOL.md` A.7。

- [ ] 固定 `OPENAI_MODEL` / 温度（harness 写死 0）/ provider / 价目表，中途不换
- [ ] `--cap 8000 --degrade stop --budget-tokens 300000`，输出到 `runs/real50`（与 mock 目录分开）
- [ ] 跑前 `python3 tests_p0.py`、`tests_cli.py`、`tests_image.py`、`tests_image_set.py`、`tests_image_album.py`、`tests_image_table.py` 全绿；报告里记 `harness.py` sha256
- [ ] 跑完看五列：`sent_tokens ≤ limit`（与 `api_prompt_tokens` 对账）、`deviation_pct` 分布（**T1–T10 标定前单独一组，T11+ 另一组**）、`cached_tokens` 非 MISSING 且记录 `cached_field`、`cap_exceeded_by_real_usage=0`、`ab_continuity` 的 `rebuild` 是否只出现在压缩轮
- [ ] 若 `deviation` 大：看 `calib_samples` 是否到 10、`cached_field` 是否命中；若 `cached` 长期 0：先查布局（rebuild 次数）与缓存 TTL（`ts_start` 间隔），再看字段映射
- [ ] 连续跑，`ts_start` 间隔不要跨过缓存 TTL
- [ ] **回查真假分开记**：只有 `recall.injected` 非空 + `pointer` 以 `cold://` 开头 + `probe.in_state_card == false` + `in_answer == true` 才记真回查；`in_state_card == true` 答对只算状态卡命中。cap 8000 跑 50 轮若未触发压缩，`recall.injected` 为空是预期，报告写「未验证」而不是成功/失败
- [ ] **失败请求口径**：`--budget-tokens` 只覆盖成功响应 usage，不是财务硬上限；报告里的「失败/重试请求 N 次（未纳入预算）」必须保留，供应商计费时用账单补记或写明未计入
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
