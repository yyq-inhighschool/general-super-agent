# GSA 記憶思維導圖（外掛詳情頁「GSA 記憶」區）

> 用途：在外掛詳情頁放一塊只讀的 **GSA 記憶** 區，用一張思維導圖展示主 GSA 當前記憶的分層結構；
> 臨時 GSA 啟動時從這塊快照**只讀繼承**，寫入走自己的 run 目錄，預設不回寫主 GSA。
> 圖例：✅ = harness 已實現（`experiments/`）；◌ = 設計，尚未實現（見 `README.md` §9）。
> 這張圖是**記憶結構圖**，不是效果證明；結論仍然只認 real50 及之後的真實 `usage`。

## 1. 思維導圖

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

## 2. 每個分支讀什麼、誰能改

| 分支 | 資料在哪 | 主 GSA | 臨時 GSA | 狀態 |
|---|---|---|---|---|
| 狀態卡 | `state.json` 的 `state_card` / `card_anchors` | 讀寫 | 只讀 | ✅ |
| 相簿 | `state.json` 的 `album` + `album/` 分割槽 | 讀寫 | 只讀 | ✅ |
| 冷日誌 | `cold.jsonl`（`cold://` 指標） | 寫 | 只讀 | ✅ |
| 會話外殼 | `state.json` 頂層：`turn_done` / `prefix_hash` / `last_ab` | 讀寫 | 獨立副本 | ✅ |
| 審計 | `events.jsonl`、`cli verify` | 只追加 | 只讀 | ✅ |
| 節點 / 分支 | 設計中的 `node_id`（`README.md` §9.3） | 只追加 | 從節點分叉 | ◌ |

## 3. 外掛詳情頁的「GSA 記憶」區（落位規格）

- **位置**：外掛詳情頁正文上方的獨立卡片，標題 `GSA 记忆`，右上角標 `只读快照`。
- **卡片內容（從上到下）**：
  1. 快照頭：`turn_done` / `prefix_hash` 前 8 位 / 生成時間；沒有節點時顯示“實時快照”，有節點時顯示 `node_id`。
  2. 第 1 節的思維導圖（靜態渲染，分支可摺疊）。
  3. 一行說明：臨時 GSA 從這份快照只讀繼承，不回寫主記憶。
- **重新整理**：主 GSA 打節點（◌）或匯出快照時更新；詳情頁不主動輪詢。
- **失敗降級**：讀不到快照就顯示「記憶快照不可用」+ 診斷路徑；不回退舊快照，不顯示半截資料。
- **不做**：不在這裡編輯或刪除記憶，不放原始對話全文，不提供“回寫主 GSA”的按鈕。

## 4. 臨時 GSA 怎麼用這塊

1. 開啟臨時 GSA → 讀取這塊的只讀快照（狀態卡 / 相簿 / 冷日誌索引）。
2. 有節點（◌）就從所選節點分叉：`card_snapshot + album_index_ref`。
3. 執行寫入落在獨立 run 目錄；結束時整體丟棄，或使用者顯式「保留這段」才另存。
4. 任何情況下都不自動並回主 GSA。

## 5. 資料來源與示例

- 快照頭取自 `state.json` 頂層：`turn_done`、`prefix_hash`（取前 8 位展示）、`state_card`、`card_anchors`、`album`、`totals`。
- 冷日誌索引取自 `cold.jsonl` 的 `cold://` 指標；**不**把原文搬進詳情頁。
- 示例（`experiments/runs/t1000`）：`turn_done=1000`，`prefix_hash=c3b9c361…`，狀態卡 14 行（含 1 條摺疊佔位與金絲雀常駐行）。
- 視覺化頁面：`docs/GSA_MEMORY_MINDMAP.zh-TW.html`（可直接嵌進詳情頁的靜態塊）。
