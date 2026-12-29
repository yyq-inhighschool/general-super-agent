# GSA 记忆思维导图（插件详情页「GSA 记忆」区）

> 用途：在插件详情页放一块只读的 **GSA 记忆** 区，用一张思维导图展示主 GSA 当前记忆的分层结构；
> 临时 GSA 启动时从这块快照**只读继承**，写入走自己的 run 目录，默认不回写主 GSA。
> 图例：✅ = harness 已实现（`experiments/`）；◌ = 设计，尚未实现（见 `README.md` §9）。
> 这张图是**记忆结构图**，不是效果证明；结论仍然只认 real50 及之后的真实 `usage`。

## 1. 思维导图

```mermaid
mindmap
  root((主 GSA 记忆<br/>只读快照))
    状态卡 ✅
      硬事实（带证据锚 att://）
      锚定字段 card_anchors
      金丝雀常驻卡
    图库 ✅
      表格行（摘要 + blob 指针）
      热区 / 冷区 / 归档
      分类分区与目录
      关键词检索（非语义）
    冷日志 ✅
      逐轮原文 cold://
      回查注入 recall
    会话外壳 ✅
      prefix_hash / last_ab
      cap / limit / budget
    审计 ✅
      events.jsonl
      verify 11 条
      totals 累计
    节点与分支 ◌
      只读节点 node_id
      临时 GSA 只读继承
      默认不回写 / 显式保留才另存
```

## 2. 每个分支读什么、谁能改

| 分支 | 数据在哪 | 主 GSA | 临时 GSA | 状态 |
|---|---|---|---|---|
| 状态卡 | `state.json` 的 `state_card` / `card_anchors` | 读写 | 只读 | ✅ |
| 图库 | `state.json` 的 `album` + `album/` 分区 | 读写 | 只读 | ✅ |
| 冷日志 | `cold.jsonl`（`cold://` 指针） | 写 | 只读 | ✅ |
| 会话外壳 | `state.json` 顶层：`turn_done` / `prefix_hash` / `last_ab` | 读写 | 独立副本 | ✅ |
| 审计 | `events.jsonl`、`cli verify` | 只追加 | 只读 | ✅ |
| 节点 / 分支 | 设计中的 `node_id`（`README.md` §9.3） | 只追加 | 从节点分叉 | ◌ |

## 3. 插件详情页的「GSA 记忆」区（落位规格）

- **位置**：插件详情页正文上方的独立卡片，标题 `GSA 记忆`，右上角标 `只读快照`。
- **卡片内容（从上到下）**：
  1. 快照头：`turn_done` / `prefix_hash` 前 8 位 / 生成时间；没有节点时显示“实时快照”，有节点时显示 `node_id`。
  2. 第 1 节的思维导图（静态渲染，分支可折叠）。
  3. 一行说明：临时 GSA 从这份快照只读继承，不回写主记忆。
- **刷新**：主 GSA 打节点（◌）或导出快照时更新；详情页不主动轮询。
- **失败降级**：读不到快照就显示「记忆快照不可用」+ 诊断路径；不回退旧快照，不显示半截数据。
- **不做**：不在这里编辑或删除记忆，不放原始对话全文，不提供“回写主 GSA”的按钮。

## 4. 临时 GSA 怎么用这块

1. 打开临时 GSA → 读取这块的只读快照（状态卡 / 图库 / 冷日志索引）。
2. 有节点（◌）就从所选节点分叉：`card_snapshot + album_index_ref`。
3. 运行写入落在独立 run 目录；结束时整体丢弃，或用户显式「保留这段」才另存。
4. 任何情况下都不自动并回主 GSA。

## 5. 数据来源与示例

- 快照头取自 `state.json` 顶层：`turn_done`、`prefix_hash`（取前 8 位展示）、`state_card`、`card_anchors`、`album`、`totals`。
- 冷日志索引取自 `cold.jsonl` 的 `cold://` 指针；**不**把原文搬进详情页。
- 示例（`experiments/runs/t1000`）：`turn_done=1000`，`prefix_hash=c3b9c361…`，状态卡 14 行（含 1 条折叠占位与金丝雀常驻行）。
- 可视化页面：`docs/GSA_MEMORY_MINDMAP.html`（可直接嵌进详情页的静态块）；各语言版本：`.zh-TW.html` / `.en.html` / `.fr.html` / `.ja.html` / `.ko.html`。
