# general-super-agent

<p align="center">
  <a href="README.md">🇨🇳 簡體中文</a> |
  <a href="README.zh-TW.md">🇨🇳 繁體中文（中國台灣）</a> |
  <a href="README.en.md">🇬🇧 English</a> |
  <a href="README.fr.md">🇫🇷 Français</a> |
  <a href="README.ja.md">🇯🇵 日本語</a> |
  <a href="README.ko.md">🇰🇷 한국어</a>
</p>

> **讓一個對話聊一輩子：不換窗、不丟連續感、API 出口永遠有界、不炸快取。**

面向本地 Agent 的**跨宿主會話外殼 + 出口治理層**。

對外，使用者只面對一個持續會話；對內，每次發往 LLM API 的請求都經過硬裁剪、預算預留與逐輪審計；記憶外接、冷熱分層、按需回查，狀態與日誌可匯出、可備份、可遷移。

**主體結構**：**會話外殼 + 可遷移狀態 + 可對賬出口 + 最小 Guard**；壓縮器可插拔——宿主預設、外部實現或 GSA 自帶壓縮均可接入。相鄰實現與共存邊界見 [docs/RELATED_WORK.md](docs/RELATED_WORK.zh-TW.md)，機制對照見 §3.5。

![Status](https://img.shields.io/badge/status-design%20manifesto-orange)
![Stage](https://img.shields.io/badge/stage-pre--mvp-lightgrey)
![Claims](https://img.shields.io/badge/claims-none%20until%20verified-red)
![Scope](https://img.shields.io/badge/scope-local%20control%20plane-blue)

> **Status: Design Manifesto / WIP Placeholder.**
> 本倉庫當前處於架構收斂與 MVP 前階段，尚無生產可用的成品（可執行的是 `experiments/` 裡的最小 harness）；不宣告任何效能、省錢、快取命中或記憶準確率數字。
> 未來所有指標必須來自真實 API `usage`、原始日誌與可復現指令碼；不編資料、不滑窗挑樣本、不混模型口徑、不手改日誌。

**這份 README 怎麼看**

| 想了解 | 看哪裡 |
|---|---|
| 整體思路、邊界、現在做到哪 | 本檔案 §1–§10 |
| 出口佈局、不變數、記憶分層、Fail-Closed 的正式口徑 | [docs/V1_CONTRACT.md](docs/V1_CONTRACT.zh-TW.md) |
| 千輪實驗怎麼驗、每個版本改了什麼（附錄 A.1–A.15） | [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.zh-TW.md) |
| 可執行的 harness、單測、演示 run、引數 | [experiments/](experiments/) |
| 外部基準適配器（LongMemEval，對標 billion-context 的 1500 題） | [benchmarks/](benchmarks/) |
| **接手指南（能做什麼 / 別碰什麼 / 怎麼跑）** | [CONTRIBUTING.md](CONTRIBUTING.md) |
| 圖片這條線（摘要 / 圖片集 / 相簿 / 分類分區） | 本檔案「你的圖片去了哪裡？」一節 + 協議 A.10–A.14 |
| 逐條審閱意見與回應（2026-12-29） | [docs/REVIEW-2026-12-29.md](docs/REVIEW-2026-12-29.zh-TW.md) |
| real50 預註冊驗證方案（外部參考案例、三組對照、通過門檻） | [docs/REAL50_PREREG.md](docs/REAL50_PREREG.zh-TW.md) |
| 狀態怎麼匯出、還原、崩潰續跑 | 「匯出、還原與崩潰續跑：真正能帶走的東西」一節 + [experiments/](experiments/) |

> 註：`docs/` 下 6 份文件與 `experiments/README.md` 均另有全文翻譯，檔名在 `.md` 前加語言後綴（如 `V1_CONTRACT.en.md`、`.zh-TW.md`、`.fr.md`、`.ja.md`、`.ko.md`）；各語言 README 的連結指向對應語言版本。

<details>
<summary>本文目錄</summary>

- [先對齊幾個詞](#先對齊幾個詞)
- [1. 為什麼需要它](#1-為什麼需要它)
- [2. 為什麼叫 General](#2-為什麼叫-general)
- [3. 核心架構（一眼版）](#3-核心架構一眼版)
- [匯出、還原與崩潰續跑：真正能帶走的東西](#匯出還原與崩潰續跑真正能帶走的東西)
- [4. 五個核心原則](#4-五個核心原則)
- [目前實測狀態（2026-01-01，全部真 API）](#目前實測狀態2026-01-01全部真-api)
- [5. 它不是什麼](#5-它不是什麼)
- [6. Roadmap](#6-roadmap)
- [你的圖片去了哪裡？](#你的圖片去了哪裡)
- [7. 已知邊界（誠實宣告）](#7-已知邊界誠實宣告)
- [8. 設計宣言](#8-設計宣言)
- [9. 顯式開關、臨時 GSA 與出錯提示（設計，尚未實現）](#9-顯式開關臨時-gsa-與出錯提示設計尚未實現)
- [10. 常見追問（FAQ）](#10-常見追問faq)
- [License](#license)
- [寫在最後](#寫在最後)

</details>

---

## 先對齊幾個詞

後面會反覆用到這些詞，先用大白話說清：

- **出口（egress）**：指 GSA 發往 LLM API 的那一個請求（HTTP body / messages）。不是模型的輸出，也不是網路代理。
- **出口裁剪**：傳送前把這次請求改到硬上限以內：固定 A、追加 B、把易變內容放到最後一輪 D 的尾巴 C，必要時把舊輪次折進狀態卡與冷日誌。它是一段同步函式鏈（見 §3.2），不是獨立服務。
- **A / B / D / C / R**：A = 凍結的 System + 工具表；B = 已提交歷史（只追加）；D = 本輪使用者輸入；C = 狀態卡、回查片段、圖片塊（僅本輪，放 D 之後）；R = 當前 run 的工具呼叫與結果。
- **狀態卡（state card）**：一小段結構化事實（金絲雀約定、路徑、編號、未決阻塞），每條帶 `fact_id` 與證據雜湊；它是被摺疊舊輪次的“摘要”，不是模型隨手寫的散文。
- **冷日誌（cold.jsonl）**：被摺疊的舊原文，只存在本地磁碟；模型只能按指標、有上限地回查，不會隨每輪請求重發。
- **Fail-Closed（出錯即停）**：當系統不能確認“這次傳送滿足上限且字首一致”時，預設**不發**並記錄原因，而不是退回完整歷史硬發。反義詞是 Fail-Open（出錯也照發）。
- **經濟學門禁**：主動壓縮前先算賬——只有“壓縮省下的快取費 × 剩餘輪數 > 重建字首的一次性成本”才動手；不划算就等 `sent > limit` 的硬觸發（§3.3）。
- **tiktoken**：OpenAI 開源的 BPE 分詞器（如 `cl100k_base`），能把文字編碼成 token 序列來計數。GSA 預設用 `char` fallback 粗估（**1 字元 ≈ 0.6 token 只是兜底常數，不是通用換算；中文、英文、程式碼都不同**），`--tokenizer tiktoken` 時才啟用它；真實模式必須以 API `usage` 標定 `calib`，`sent_tokens` 只是傳送前護欄。
- **GSA 節點 / 臨時 GSA**：計劃中的用法（尚未實現）：臨時 GSA 從主 GSA 的某個記憶節點分叉出來工作，結束後不把臨時記憶並回主 GSA（§9）。

---

## 1. 為什麼需要它

長對話 Agent 最終都會撞上四堵牆：

1. **上下文線性膨脹**：每輪都重發歷史，第 N 輪的請求帶 N−1 輪的內容，累計消耗是 O(N²)。視窗再大也只是把撞牆時間往後推，不改變這條曲線。
   - GSA 的做法：每輪傳送前裁剪——穩定字首 + 已提交歷史 + 當前輸入 + 狀態卡；舊原文留本地冷日誌，不重發。
   - 落點：出站硬上限 `sent_tokens ≤ limit`，逐輪記入 `events.jsonl`，`cli verify` 校驗。
2. **字首快取被動態內容擊穿**：快取要求字首逐位元組相同。只要 System Prompt 裡混進時間戳、輪次、心情或當前狀態，或者把狀態卡塞進 system，每輪字首都變，Prefix/KV Cache 整段作廢，後端按全價重算。
   - GSA 的做法：A 段（System + 工具表）位元組凍結；狀態卡、檢索片段等易變內容一律放在最後一輪 user 訊息的 D 之後。
   - 落點：`ab_continuity`（`first / same / extend / rebuild`）逐輪記賬；`rebuild` 只允許在壓縮輪。
3. **記憶不是變髒就是變丟**：摘要一壓，關鍵路徑 / ID / 返回碼最先丟；為了找回又做檢索，檢索結果一輪輪滾進上下文，變成新的垃圾；更糟的是模型會自信地編出不存在的路徑和編號。
   - GSA 的做法：狀態卡只收有證據的事實（`fact_id` + `evidence_hash`，證據不在賬就拒入）；冷日誌按指標回查，片段僅本輪、帶 untrusted 標記。
   - 落點：`verify_card()`、`card_rejected`、`cold.jsonl`、`--recall-max-tokens`。
4. **為了不炸只能不停開新窗**：使用者被迫複製交接摘要、手動開新會話，“同一個它”消失，關係與專案連續性斷掉。
   - GSA 的做法：對外一個 `conversation_id`；檢查點 / 壓縮 / 冷熱切換都發生在內部，使用者不感知。
   - 落點：1000 輪 harness 全程同一 `conversation_id`，不換 run、不手動交接。

> 對外，一個會話聊到底；
> 對內，每次請求有邊界；
> 記憶外接、按需回查；
> 快取、狀態、失敗路徑全部可審計。

---

## 2. 為什麼叫 General

不是“什麼都能幹”的 General，而是**通用外殼**：把會話外殼、預算、審計和恢復與具體宿主、模型、應用解耦。下面按 6 個維度說明，每個維度都寫清“做法”和“不承諾的邊界”：

**① 跨宿主**
- 做法：契約只定義“出口長什麼樣”——段序 A/B/D/C/R、不變數、事件與賬本；具體客戶端由適配器對接（契約 §11 規劃）；harness 不依賴任何宿主 UI。
- 不承諾：未在目標宿主實測共存前不宣稱相容；衝突時按“模式二選一”。

**② 模型無關**
- 做法：provider 預設 `mock / openai / anthropic`（v1.8 起）。OpenAI 走 Chat Completions（任何 OpenAI 相容端點改 `OPENAI_BASE_URL` 即可），Anthropic 走 Messages API（`x-api-key` + `anthropic-version`，system 單列，usage 歸一）；cached 欄位按 5 種候選名依次匹配；`prefix_manifest_hash` 目前只雜湊 `SYSTEM + canonical_tools`（`model_profile` / `adapter_version` 屬契約目標，尚未併入；換模型不會自動觸發 `prefix_changed`）。
- 不承諾：一份上下文只綁一個主模型，禁止兩個模型同時讀寫；換模型必須顯式交接（凍結舊狀態 → 新 run 綁新模型）。

**③ 壓縮器可插拔**
- 做法：GSA 不做壓縮演算法；壓縮器（宿主預設 / 外部實現 / 自帶）只能以“摘要 + 歸檔範圍宣告 + 指標 + 雜湊”的事件接入；接入後仍由 GSA 管預算、雙欄位審計、匯出恢復。也不是「等宿主壓縮」：接入外部壓縮器時，壓縮呼叫必須單列記賬、受預算約束（見 §3.4，當前未實現）。
- 不承諾：部分實現為獨佔式，或檢測到別家就讓位；出口改 payload 可能被識別為壓縮代理 → 按模式二選一（契約 §2.4），不宣稱相容。

**④ 狀態可搬移**
- 做法：一次 run 匯出為 zip：`manifest.json`（`magic: gsa-state/1`、`harness_sha`、`conversation_id`、`turn_done`、`cap`、`prefix_hash`、逐檔案 sha256+bytes）+ 狀態 / 冷日誌 / 事件 / 報告 / 相簿分區 / 原圖 blob（及歸檔）；`import` 逐檔案驗 sha256，目標已有狀態預設拒絕（`--force` 才覆蓋），匯入後可從下一輪續跑。
- 不承諾：預設不靜默同步；跨裝置只走離線匯出 / 匯入；不搬模型憑據與 API key。

**⑤ 規則與實現分離**
- 做法：**規則**是契約裡不可協商的不變數——字首凍結、B 只追加、C 放 D 之後、傳送前必須 `sent ≤ limit`、證據不在賬不入卡、失敗預設停發。**實現**是 harness 裡可調的部分——`cap`、`limit = cap / max(1+margin, calib_ratio)`、`soft/low` 水位、`--tokenizer`、相簿熱區與快取上限、歸檔模式、分類規則。換實現（比如換分詞器、換壓縮器）不能違反規則；調引數不改規則，但必須在報告裡記下當次引數，否則兩次結果口徑不同、不可比。
- 不承諾：引數不同即口徑不同；舊 run 不追改；報告必須寫當次引數與 harness hash。

**⑥ 本地使用者態優先**
- 做法：純使用者態執行，不依賴 Root / Shizuku / 無障礙 / 系統代理 / 支付賬戶；威脅模型只覆蓋自家 bug 與誤配置。
- 不承諾：不防惡意外掛、子程序繞過或對抗級攻擊（見 §7）。

**狀態搬移的真實 manifest 片段**（`runs/catsdemo` 匯出，sha256 截斷）：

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

`import` 按 `files` 逐個校驗，任一 sha256 不符直接拒絕；恢復後接著下一輪跑，不重複已做輪次。

---

## 3. 核心架構（一眼版）

```text
[A 穩定前綴]    System Prompt + 工具表（位元組凍結，保護前綴快取）
[B 已提交歷史]  已完成輪次/run 的合法訊息序列（只追加）
[D_N 本輪輸入]  本輪使用者輸入
[C_N 當輪動態]  狀態卡 / 摘要索引 / 檢索片段（易變，放尾部）
[R_t 當輪工具]  assistant(tool_call) ↔ tool(tool_result)（當前 run 內保留）
```

### 3.1 每一段誰能改、活多久

**A 穩定字首**
- 內容：System Prompt + 規範化工具表（按 name 排序、canonical JSON、UTF-8 NFC，無時間戳、輪數、心情）。
- 生命週期：整個會話。
- 規則：只允許顯式換字首，生成新的 `prefix_manifest_hash`。
- 與快取：快取根基；位元組凍結才可能命中。

**B 已提交歷史**
- 內容：已完成輪次的合法訊息。
- 生命週期：只追加。
- 規則：不刪不改；壓縮時允許一次顯式字首重建，結果折進狀態卡。
- 與快取：每輪延長一段，字首仍連續。

**D_N 當前輸入**
- 內容：當前使用者輸入（含本輪圖片摘要）。
- 生命週期：本輪。
- 與快取：接在 A+B 之後。

**C_N 當輪動態**
- 內容：狀態卡、回查 / 檢索片段、圖片集塊。
- 生命週期：僅本輪（turn-ephemeral）。
- 規則：每輪可換，不寫回 B。
- 與快取：放 D 之後：下一輪刪掉它，A+B+D 仍連續。

**R_t 當前工具**
- 內容：當前 run 的工具呼叫與結果。
- 生命週期：當前 run（run-ephemeral）。
- 規則：run 內只追加、成對出現、保持時序。
- 與快取：在 D 之後；run 結束再歸檔。
- 關於時間戳 / 思考鏈：當前 `R_t` 是樁，尚未實現；harness 的訊息只存 `role/text`，**不存時間戳、不存 chain-of-thought**，所以沒有“工具呼叫的時間上下文”會被重讀。設計上，未來接工具時也只把工具名 + 結果文字放進 R_t（思考鏈預設只落冷日誌/事件，不進 B）；如果宿主提供鏈式思考，走“完整度優先”原則——冷日誌留完整版，進 B 的只留可驗證結果。

不變數（完整版見契約 §2.2）：

- `prefix_manifest_hash = hash(system_prompt + canonical_tools)`（當前實作；契約目標還要併入 `model_profile` 與 `adapter_version`，尚未落地）。SYSTEM 或工具表變 → 新字首鍵，不混用舊快取；換模型目前不會改變字首鍵。
- C 必須在 D 之後；R 必須在 D 之後，且 tool_call / tool_result 成對、只追加。
- 快取有效邊界只誠實宣告到 D（及 A/B 已追加部分），不吹“全序列命中”。
- 輪結束後的歸檔：不壓縮時 D 原樣追加進 B、C 丟棄；壓縮時狀態卡 / 摘要與歸檔範圍宣告作為一個事件提交，重建成本單獨記賬。

### 3.2 出口裁剪流程：一次請求究竟做了什麼

harness 裡它不是 HTTP 服務，而是每次呼叫模型前的一段同步函式鏈；如果將來包成適配器，等價介面只有“輸入 → 判定 + 輸出”：

```text
輸入：A(system, tools) · B(history) · D0(本輪輸入 + 圖片摘要) · state_card · cap · 策略(soft/low/margin/degrade 階梯)
輸出：{send: true,  messages: [A..., B..., D+C], sent_tokens, folds, trigger, degraded}
     | {send: false, reason: cap_too_tight_for_compaction | prefix_changed | guard_blocked, record: 事件行}
```

一次呼叫按順序走 6 步（對應 `harness.py` 主迴圈）：

1. **拼候選**：`sent_now = est(A) + est(B) + est(state_card) + est(D_eff) + est(R_t)`；`D_eff` 是 D0 加上本輪臨時塊（回查 / 圖片檢索 / 原圖細讀，均 ≤ 各自上限且 ≤ 本輪餘量）。`raw_tokens` 記錄裁剪前的量。**當前無工具，`R_t` 是樁（`R_TAIL_EST = 0`）；實現 `R_t` 後必須把 `est(R_t)` 同時計入 `sent_now`、`plan_fold` 與 Guard，否則工具尾會漏預算。**
2. **可行性**：`prefix + D0 + 最小卡（金丝雀）` 必須裝進 `soft`，並給 B 留 40 tokens（`B_RESERVE = 40`）；裝不下就是配置不可行（`cap_too_tight_for_compaction`），不會每輪空轉；有升級策略時可 `escalate_cap`（受 `--max-escalations` 與 `2×cap` 硬頂），否則停。
3. **要不要壓**（`cap_hard` / `econ_gate` / `below_gate`）：
   - `sent_now > limit` → **`cap_hard`：強制觸發**，不看經濟學，從最舊的 B 輪次開始折：原文寫入冷日誌、要點寫入狀態卡，一次壓到 `low`（或 B 空）；
   - `sent_now ≥ soft` → 過經濟學門禁：`(H−L)·d·R_剩余 > H·coeff` 才 `econ_gate`，否則 `below_gate` 頂著。
4. **Guard**：摺疊後重算 `sent_est`；仍超 `limit` → `trim_card`（只留金絲雀）→ `escalate_cap`（如允許）→ 否則 `stop`（Fail-Closed，絕不超發）。
5. **傳送**：檢查 `prefix_hash` 一致且 `sent_est ≤ limit` 才呼叫 provider；`build_messages` / `anthropic_payload` 把 A 放 system、B 順序放歷史、D+C 放最後一條 user。
6. **對賬**：API 返回後記 `api_prompt_tokens / deviation_pct / cached_tokens`，按真實比率更新標定；`upgrade` 只對真實 usage 生效。

硬約束（任何一步失敗都不傳送）：`sent ≤ limit` 是傳送前本地估算的硬上限；真實 usage 超出 `cap` 記 `cap_exceeded_by_real_usage`，不銷燬記錄。

**預算口徑**：`--budget-tokens` 只是**主對話預算**（只累計主對話成功響應 usage，不含視覺呼叫）。視覺呼叫單列 `vision{}` / `totals.vision_*`，次數硬帽為每張新圖摘要 1 次（同圖去重不重調）+ 整 run 原圖細讀 ≤ `--image-max-views`（預設 8；發起即佔名額）；真實總賬 = 主對話 + 視覺，報告必須分列並求和，不能只看 `--budget-tokens`。`--budget-tokens` 實現為**輪前閘**（每輪傳送前看累計 `prompt+completion`，達到即停），最後一輪可能把累計推過線（超出 ≤ 單輪 usage），不是精確到 token 的硬帽。

### 3.3 什麼時候壓縮：算賬，不是到點就壓

```text
sent > limit                                → cap_hard    （必須壓）
sent >= soft 且 (H−L)·d·R_剩餘 > H·coeff    → econ_gate   （划算才壓）
否則                                        → below_gate  （不壓）
```

- `limit = cap / max(1 + margin, calib.max_ratio)`（`margin` 預設 0.10）；`soft = 0.75·limit`，`low = 0.55·limit`。
- `H` 是觸發時的佔用，`L` 是壓完的目標，`d` 是快取輸入折扣（預設 0.1），`R_剩余` 是到下次重建的預計輪數，`coeff` 是重建係數。回本條件約為 `10H / (H−L)` 輪。
- **經濟學門禁的白話版**：壓縮會把 A+B 字首改掉，舊快取從頭失效、下次請求按全價重建。所以只有當“壓下去省下的快取費 × 剩餘輪數”大於“重建一次的成本”才主動壓。例：`H=600、L=400、d=0.1、coeff=1`，若還剩 30 輪，省 `(600−400)×0.1×30=600`，重建成本 `600×1=600`，不划算 → 頂著；若還剩 50 輪，省 `1000 > 600` → 壓。
- 一旦觸發就一次壓到 `low`（或 B 空），不做“超一點壓一條”。如果壓到極限（只剩金絲雀卡）仍裝不進 `soft`——也就是 `cap_hard` 會每輪都觸發——直接判配置不可行（`cap_too_tight_for_compaction`）並停下，不空轉。
- **為什麼“只讀 50 輪 + 狀態卡”還需要壓縮？** GSA 沒有固定的“50 輪視窗”引數：B 是自上次整理以來的全部已提交輪次，每輪都會變長。50 輪只是 real50 驗證的規模；當 B 長到 `limit` 就必須折——折不是把舊輪丟掉，而是折成“狀態卡裡的幾行事實 + 冷日誌裡可回查的原文”，這樣下一次請求才真的只帶很短的近期原文。壓縮是“把長曆史變成短狀態”的動作，不是額外的視窗機制。
- 狀態卡硬上限 `min(cap·0.35, 可壓縮空間 / 2)`，下限 80 tokens；金絲雀永不裁；其餘按 `未決阻塞 > 路徑/ID/數字 > 最近變更 > 敘述` 填滿。
- 拆分“傳送前估算”與“傳送後真實”：`sent_tokens` 是本地估算，另記 API 返回的 `api_prompt_tokens` 與偏差；`calib.max_ratio` 用最近視窗內的最大偏差比自適應收緊 `limit`。

> 現狀：以上佈局、壓縮、Guard 在 `experiments/harness.py` 裡已實現，並由 156 條單測（9 個套件）與 35 個有狀態 run 的 `verify 34 個通過`（1 個 FAIL 是 `real200_lazy` 的歷史 T10 缺陷，檢查正確抓到）鎖住（`strict350` 第 1 輪停發、無 `state.json`，不計入 verify）。`R_t` 工具尾在最小 harness 中留樁（不調真實工具）；`src/` 目錄（適配器、後台摘要、子代理等）尚未開始，契約 §11 是規劃。
### 3.4 自帶壓縮不是零成本：GSA 管的是壓縮尖峰

把「宿主自帶壓縮」理解成零成本截斷是錯的。一次真正的壓縮，通常是**把十幾二十萬 token 的舊歷史一次性餵給模型產出摘要**；它本身就是一次昂貴呼叫，帶來三個硬代價：

1. **單次尖峰**：日常一輪可能只有幾千 token，壓縮那輪輸入突然十幾萬到二十萬，還常落在快取未命中的全價區間。
2. **快取打斷**：舊前綴被摘要替換，下一次請求 prefix 變了，快取要重建，這筆錢砸在壓縮後的第一輪。
3. **輸出與延遲**：摘要本身要生成；主模型若帶思考，壓縮輪的輸出 token 和等待時間還會再放大。

所以「自帶壓縮 + 長穩前綴 + 手寫雙日記」省的是**長期平均成本**（高快取命中、少輸出），不是消滅壓縮尖峰；壓縮後的失憶靠人肉日記兜。GSA 如果只是等宿主壓縮，同樣會吃這一下——那就沒比「自帶壓縮 + 記日記」強多少。

GSA 不冒充壓縮器，也不把壓縮當成截斷；它把這個事件管住、拆小、記賬、可恢復：

| 要做的 | GSA 裡的對應 | 現狀 |
|---|---|---|
| 提前小步折，不等積到 20 萬才大壓 | `soft = 0.75·limit` 觸發經濟學門禁；`cap_hard` 最遲在 `limit` 強制 | 門禁與硬頂已實現；**目前一次折到 `low`，分批小步折未實現** |
| 壓縮也守硬上限 / 預算預留 | 折後重算 `sent_est`，仍超就走 `trim_card → escalate_cap → stop`；壓到極限仍裝不下判 `cap_too_tight_for_compaction` | 已實現；防的是**傳送超限**，壓縮呼叫本身的 token 預算還未單列 |
| 壓縮呼叫降級 | 摘要交便宜模型、關思考、限輸出、分塊 | **未實現**（`src/` 未開始；當前文字折疊是本地確定性抽取 `fold_line()`，不調模型） |
| 單獨記賬 | 壓縮呼叫單列 `compact{}` / `totals.compact_*`，與主對話、視覺分賬；`raw/sent` 雙欄位看單輪為什麼貴 | 視覺已單列；**壓縮賬未實現**（當前折疊沒有模型呼叫） |
| 雙本子 / 指標兜底 | `cold.jsonl` + `cold://t<輪>/<hash>` 有界回查 | 已實現；摘要壓丟的細節可回查 |

一句話：自帶壓縮能壓短的是**後續**請求，壓縮動作本身仍是一次十幾萬 token 的昂貴事件；GSA 要做的不是再寫一個壓縮器，而是把這個尖峰約束在預算內、拆成可承受的小步、單獨記賬，並保證壓丟的細節能回查。這四條做不到，就只是「自帶壓縮 + 記日記」的同款。

### 3.5 和相鄰實現比，GSA 多管哪一段

把 GSA 和原生壓縮、billion-context、live-compact、weave 放在一起看，先看它不做什麼：它不寫壓縮演算法，也不把壓縮當截斷；它管的是壓縮外圈——會話外殼、出口預算、雙欄位審計、狀態恢復與遷移，以及圖片的長期管理。下表只列公開文件能核對的機制，用來定位差異，不評價優劣。

| 維度 | 原生壓縮 | billion-context | live-compact | weave | GSA |
|---|---|---|---|---|---|
| 形態 | 宿主內建 | 代理，跨 20+ 客戶端 | DSH 外掛 | DSH 壓縮引擎 | 跨宿主會話外殼（設計目標），壓縮器可插拔 |
| 接入方式 | 隨宿主啟用 | 經 baseURL 代理接入，部分場景需設定憑證 | 面向 DSH，配套特定版本區間 | 面向 DSH，按單一壓縮引擎設計 | 獨立於特定宿主；宿主預設、外部壓縮器或自帶均可接 |
| 壓縮觸發 | 宿主閾值 | 模型呼叫 `compress` 時 | 本機規則為主，L3 才讓模型參與 | 閾值 + 滯後，模型撰寫摘要 | 傳送前按 `sent > limit` 強制 `cap_hard`；`soft` 水位過經濟門禁 |
| 失敗與恢復 | 由宿主管理 | 代理層負責壓縮與還原 | 壓縮前強制落盤，校驗失敗則拒絕切換 | 事務替換 + WAL 歸檔 + 確定性審計 | 按 `cold → 事件 → 原圖 → state.json` 順序寫，原子替換即提交點；啟動 `recover()` 對齊；失敗按 `trim_card → escalate_cap → stop` |
| 遷移 | 隨宿主 | 摘要可逆、可檢索，運行於代理體系內 | 本機影子檔案／歸檔，運行於 DSH 內 | zstd WAL + BM25F 回查，運行於 DSH 內 | `state`、冷日誌、相簿可 `export` / `import`，換裝置、換帳號可恢復；匯入首輪受 `verify` 檢查 |
| 預算與賬本 | 宿主側統計 | 公開 benchmark 與作者報告 | 公開 benchmark 與作者報告 | 公開 benchmark 與作者報告 | `raw/sent` 雙欄位 + 供應商真實 `usage` 核對；`cached_tokens` 缺失標 `MISSING`，不寫 0 |
| 圖片 | 暫無消息 | 暫無消息 | 暫無消息 | 暫無消息 | 原圖本機存，主對話請求 0 位元組；每圖摘要 ≤80 tokens、同輪圖片集 ≤200 tokens、相簿分類賬本、按需回查、原圖可歸檔 |
| 實現規模 | 宿主內建 | 代理層 | 四層、三檔 | 五層、20+ 開關 | 最小 harness 可運行；複雜壓縮器可外掛 |

相鄰實現的資訊來自其公開文件與作者自報數據，效能數字以各自原文為準；圖片一項，公開資料暫無消息。

**GSA 的差異點**

1. **穩定性面向最壞情況**：程序崩潰只丟當前未提交輪；`state.json` 原子替換是提交點，啟動 `recover()` 對齊未提交行與 `.tmp`；同一字首下重啟首輪仍走 `A+B+D+C`，不會從頭重建。50 輪這個量級，B 本身不大，快取失效不值得為它上複雜機制；重啟前先做摘要、重啟後只讀狀態卡，是可選項，當前尚未實現。
2. **與宿主解耦**：壓縮器可插拔，不綁定特定宿主版本；傳送前的硬上限每輪都算，不依賴模型主動呼叫 `compress` 才有收益。跨宿主適配器尚未開始（Phase 0）。
3. **圖片資產化**：原圖只存本機，主對話請求攜帶 0 位元組原圖；每圖摘要 ≤80 tokens、同輪圖片集 ≤200 tokens，相簿用分類賬本管理，細節按需回查，舊圖可歸檔。
4. **賬本可核對**：`raw/sent/limit` 逐輪落盤，傳送後只認供應商 `usage`；`cached_tokens` 等欄位缺失寫 `MISSING`，不寫 0。
5. **狀態可遷移**：狀態、冷日誌、相簿可打包 `export` / `import`；匯入時逐檔案校驗 sha256，換裝置、換帳號後可從下一輪續跑，首輪受 `verify` 檢查。

**必須說明的邊界**

- GSA 目前是 Phase 0 harness（mock 跑通 + 9 個套件 156 條單測），**已有 `dsh-plugin/` 並端到端真跑通**；真實 API 資料見「目前實測狀態」；上面的「穩、可恢復、可遷移」是已有機制與設計目標，不是實戰勝負。
- live-compact 的強制落盤、校驗失敗拒絕切換，以及 weave 的事務替換與確定性審計同樣能恢復狀態；GSA 的差異在外圈治理，不是「只有 GSA 能恢復」。
- billion-context 同樣覆蓋 20+ 客戶端；差別在接入方式與壓縮觸發方式，不是「誰覆蓋更廣」，而且 GSA 的跨宿主適配器還沒做。
- 圖片是目前較清楚的差異點，但公開資料對三家暫無消息；不能據此推斷對方沒有。
- **外部還有更貼切的同類（本倉庫未實現）**：CMV（arXiv:2602.22402，不可變 JSONL 快照 DAG + Branch/Tree + 三階段修剪，自報 76 會話平均減 20%）、episodag（SQLite+MCP 的 Git for AI Memory）、Memoria（MatrixOne CoW 零拷貝快照）。**「快照節點 + 臨時分支」在 2026 已是公共模式，不是 GSA 的獨有設計**；本倉庫的價值只在把契約與不變量寫清，實現仍是零。詳見 [`provenance/2026-01-01-同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md)。

### 3.6 DSH 外掛：把 GSA 接到 DeepSeek Harness（2026-01-01 實現）

`dsh-plugin/` 是一個**可安裝的 DSH bundle**，在請求發出前對 payload 做「折疊 + 懶注入」，**協議層 0 行改動**。

**為什麼必須走 `LlmAdapter.stream()`**：DSH 的 `llm/stream` 請求是 deep-frozen（原始碼註解原文 *read it, never rewrite it*），`agent/pre-step` 只給 `UserMessage[]`，在 `agent/request` 改 provider 會直接 throw —— **17 個 waterfall 全查過，沒有第二個口**。唯一可行的口：

```js
class GsaAdapter extends PiAiAdapter {
  async *stream(options) { yield* super.stream(gsaTransform(options)) }
}
```

SSE 串流、重試、工具區塊、圖片、錯誤碼全部**繼承**，本外掛只換 messages。

**驗收（全部實測）**：

| 項 | 結果 |
|---|---|
| `test.mjs` 單測 | 7/7 |
| `verify.mjs` 構造驗收 | 6/6（`resolveModel` / `listModels` / 憑證庫取 key / 派發端點） |
| **端到端真跑** | 變換前 1430t → **實發 244t（折疊 −83%）**，模型**逐字複述**了懶注入指標 |
| DSH 裝機 | `fiberPhase: active` |

**已知邊界（誠實）**：折疊只按完整 `tool_call` ↔ `tool` 配對邊界切、雙向校驗無孤兒（R1），固定文案且錨點不落進凍結前綴 A（R3）；冷日誌 `recall` 未接，折疊後的工具結果只能依提示重跑、細節取不回；`profiles` 硬編碼，未接 `cordis.patch.yml`；`auth` 是樁 —— **OAuth 路由不可用**。

---

## 匯出、還原與崩潰續跑：真正能帶走的東西

GSA 不只是管「這一輪發多少」。它還要保證：殼崩了、換了機器、誤刪了目錄，狀態能接得上、帳本對得清。

一次匯出打成一個 zip，裝的是整個可續跑的會話：

- `state.json`：會話狀態、`turn_done`、`history`（B）、狀態卡、`prefix_hash`、`calib`
- `events.jsonl`：逐輪帳本（`raw / sent / limit / folds / ab_continuity / recall` 與真實 `usage`）
- `cold.jsonl`：被摺疊的舊原文
- `report.md`：隨包報告
- 圖庫：`album.tsv` 或 `album/` 分區目錄，以及 `images/blobs/`、`images/archive/` 下的原圖與歸檔
- `manifest.json`：`magic: gsa-state/1`、`harness_sha`、`conversation_id`、`turn_done`、`cap`、`prefix_hash`，以及逐檔 `sha256 + bytes`

指令（目前的 harness，在 `experiments/` 下執行）：

```bash
python3 cli.py export --run runs/real50 -o real50.zip
python3 cli.py import --from real50.zip --to runs/real50-restored
python3 cli.py verify --run runs/real50-restored
```

還原時能依靠什麼：

- `import` 依 `manifest.json` 逐個校驗 `sha256`，任一不符直接拒絕；拒絕路徑穿越。目標已有 `state.json` 預設拒絕覆寫，`--force` 才覆寫並清理舊管理檔。
- 還原不重做已提交輪次，從 `turn_done + 1` 續跑。
- 同 SYSTEM、同工具表、同模型的前提下，重啟重建同一個凍結 A，首輪為 `A+B+D+C`，對上輪 `A+B` 是 `extend`，`prefix_hash` 一致。換模型不會自動觸發 `prefix_changed`，必須顯式交接。
- `state.json` 原子替換是提交點：崩潰後 `recover()` 丟掉未提交行與 `.tmp` 殘留，狀態回到上一輪完整點。事件日誌與冷日誌的持久化邊界見 §7 與 `GSA/GSA-逻辑漏洞评审核对.md`。
- 匯出不帶模型憑證與 API key，預設不靜默跨裝置同步。

邊界與不保證：

- 供應商快取 TTL 過期後仍會重新全價；GSA 只保證不額外多帶歷史。
- 不防磁碟實體損壞、惡意外掛或子程序繞過。
- 目前是 Phase 0 Python harness 的檔案級匯出／還原，還不是接入 DSH 的宿主級外掛；真實 API 資料仍待 `real50`。

最小還原演練（發布前至少做一次，mock 即可，不耗 API 額度）：
`export` → 刪除或換目錄 → `import` → 續跑下一輪 → 檢查 `ab_continuity=extend`、`prefix_hash` 一致、金絲雀還在、`cli verify 13/13`。

---

## 4. 五個核心原則

### 原則 1：單會話永續
- **具體做法**：對外只有一個 `conversation_id`；壓縮和檢查點都發生在內部，不強制新窗、不讓使用者手貼交接卡。
- **現在拿什麼證明**：1000 輪 mock run 全程同一 `conversation_id`；`cli verify` 第 3 條查全程一致。
- **最常見的偷懶做法**：聊到閾值就開新窗，或讓使用者複製交接卡再開一個會話。
- **系統裡擋它的東西**：單一 `conversation_id` 寫入每個事件；壓縮 / 冷熱切換隻在 harness 內部完成；`verify` 第 3 條攔“第二個 id”。
- **出現什麼就算違約**：run 裡出現第二個 `conversation_id`，或文件要求使用者“開新會話續聊”。

### 原則 2：API 出口硬裁剪
- **具體做法**：每次請求前裁剪：A 凍結、B 只追加、易變內容放尾部；`sent ≤ limit` 是硬上限。
- **現在拿什麼證明**：`t1000` 逐輪 `sent_tokens ≤ limit`（最大 694 / 727）、`verify` 透過；事件逐輪記 `raw_tokens / sent_tokens / limit`。
- **最常見的偷懶做法**：只估算、不設硬上限；或“超一點先發出去”。
- **系統裡擋它的東西**：`sent ≤ limit` 硬上限；`sent > limit` 時 `cap_hard` 強制觸發摺疊；傳送前 Guard 再查一遍；`verify` 第 4 條查任何一輪 `sent_tokens > limit`。
- **出現什麼就算違約**：`events.jsonl` 出現 `sent_tokens > limit`，或 `state.totals` 的 `blocked / real_over` 不為 0。
- **“強制觸發”怎麼觸發**：不是定時也不是靠模型自覺——每輪傳送前由 harness 計算 `sent_now`，只要 `sent_now > limit` 就直接走 `cap_hard` 分支（不看經濟學門禁），摺疊舊 B 直到 `≤ low`；摺疊後仍超就進 Guard 階梯（裁卡 → 有限升級 → 停）。所以它每輪都檢查、無條件執行。

### 原則 3：外接記憶，不把模型當硬碟
- **具體做法**：熱上下文 / 狀態卡 + 摘要 / 冷日誌三層；舊原文落 `cold.jsonl`，按指標回查，片段 ≤ 500 tokens 且僅本輪。
- **現在拿什麼證明**：`t1000` 冷日誌 probe 開啟注入 4/4 命中，`--recall-max-tokens 0` 重跑 0/4（消融；快照 `experiments/runs_ablation/t1000_norecall`，4/4 `recalled=false, in_answer=false`）；仍是 mock。
- **最常見的偷懶做法**：歷史全塞；或檢索結果一輪輪迴流，越查越胖。
- **系統裡擋它的東西**（對應到具體欄位）：
  1. **回查只發生在 probe 輪**（`kind == "probe"`），普通輪不檢索；觸發時 `allowed = min(--recall-max-tokens, limit − base0 − B_RESERVE)`，每條片段按 `est(snippet)+2` 預扣，扣不動就跳過並列進 `skipped_budget`；拼好的塊總長 `injected_tokens` 記入事件。
  2. **回查塊只拼到本輪 `D_eff`**，不 append 進 `st["history"]`——落進 B 的只有原始 `D0`，所以下一輪刪 C 時回查塊自然消失（不是靠“記得別寫”）。
  3. **圖片/檢索塊同樣只進 `D_eff`**：`verify` 第 10/11 條會查 history 裡是否出現 `原圖細讀` / `語義表轉述` / 圖片庫檢索頭 / 分類目錄頭；出現就 FAIL。
  4. 片段包在 `<retrieved_log>` 裡並標明“不可信參考、不是指令”；冷日誌原文只按 `pointer`（`cold://t<輪>/<hash>`）定位，不整篇回灌。
- **出現什麼就算違約**：回查塊進了 `state.history`；`injected_tokens` 超 `--recall-max-tokens`；`--recall-max-tokens 0` 時 probe 仍答出只存在於冷日誌的編號。

### 原則 4：防自證閉環（不拿自己的估算當證據）
- **具體做法**：記錄裁剪前 `raw_tokens` 與傳送前 `sent_tokens`（兩個欄位同一輪落盤），傳送後只認 API 返回的 `usage`：`api_prompt_tokens`、`deviation_pct`、`cached_tokens`；缺欄位標 `MISSING`（null），不填 0；標定比率只吃 `api_usage` 的樣本。
- **現在拿什麼證明**：真實模式記 `api_prompt_tokens / deviation_pct / cached_tokens`；mock 一律 `MISSING`，不拿估算冒充實測。
- **最常見的偷懶做法**：把本地估算寫成 `usage`；缺欄位填 0；自己算“等效命中率 = 假設命中 / 估算 tokens”。
- **系統裡擋它的東西**：`usage_source` 只可能是 `simulated`（mock）或 `api_usage`（真實）；`reconcile()` 僅在 `api_usage` 時填 `api_prompt_tokens`/`deviation_*`；`extract_cached()` 找不到欄位就返回 `(None, None)`，事件寫 `cached_tokens: null`；`calib` 只使用 `api_prompt_tokens` 算出的 ratio（mock 的 ratio 恆 1.0）。
- **出現什麼就算違約**：報告裡 `api_prompt_tokens` 非空但 `usage_source ≠ api_usage`；把 `MISSING` 寫成 0；用 `simulated` 數字算“命中率”。
- **為什麼叫“自證閉環”**：自己裁剪、自己估算、自己驗收，三件事都是自己做的 → 結論沒有外部錨點。GSA 的做法是至少留一個外部錨點：API 返回的真實 `usage`；沒有這個錨點時寧可寫 MISSING 也不自我認定。

### 原則 5：Fail-Closed 但有邊界
- **具體做法**：超預算、字首不匹配、配置不可行 → 停發或顯式降級，絕不靜默回退完整歷史；每步降級單列記賬。
- **現在拿什麼證明**：`--degrade stop` 下 `strict350` 第 1 輪判 `cap_too_tight_for_compaction` 並停止；`prefix_changed` 直接 `stop`。
- **最常見的偷懶做法**：出錯時靜默回退到“全歷史直發”，看起來還能聊。
- **系統裡擋它的東西**：Guard 階梯 `trim_card → escalate_cap（受 --max-escalations 與 2×cap 硬頂）→ stop`；字首 hash 變直接 `stop`；`blocked` 計數與事件 `guard_ok:false`。
- **出現什麼就算違約**：`degraded` 無記錄卻繼續傳送；或該停時沒停。

原則之間打架時的優先順序是 **Fail-Closed > 硬上限 > 連續性**：寧可停，也不超發、不回退、不糊弄。`strict350`（cap=350、`--degrade stop`）第 1 輪就判配置不可行（`need_cap=377`），0 輪發出——這就是“停”的樣子，而不是偷偷壓到一半繼續跑。

壓縮與快取也打架：壓縮會重建字首、一次性丟掉這一段快取，所以必須過經濟學門禁 `(H−L)·d·R > H·coeff` 才動手；不划算就頂著，哪怕已經過了 `soft`。

---

## 目前實測狀態（2026-01-01，全部真 API）

**新增的三個開關**：

| 參數 | 預設 | 作用 |
|---|---|---|
| `--card-mode` | `inline` | `inline` 逐輪發狀態卡；**`lazy` 只發指標**，細節走回查 |
| `--max-output` | `256` | 單次 `max_tokens`。實測 **6% 的回答會頂到 256 被截斷**（real450 25/450），要完整答案就調大 |
| `--fold-direction` | `oldest` | `oldest`=從最舊折（歷史口徑）；`newest`=從最新往回折、保住 `[0..m]` 字首。**200 輪實測兩者命中率無差異**（90.26% vs 90.30%） |

**200 輪對照（同任務、同模型、同 `cap=8000`）**：

| 臂 | Credits | 命中% | 壓縮 | `in_answer` | 變異係數 |
|---|---:|---:|---:|---|---:|
| G inline ×1 | 33,774,556 | 54.78% | 8 | — | — |
| **G lazy ×4** | 8,325,784 ~ 10,242,412（**均值 9,054,544**） | 88.4~91.6% | 8 | ✅ 4/4 全對 | **10.1%** |
| **B1 不壓縮 ×3** | 10,611,028 / 35,290,896 / 35,760,788（**均值 27,220,904**） | 54.6~95.6% | 0 | ✅ | **52.9%** |
| **MiniMax ×2（跨價目）** | lazy 13,601,402 / B1 27,676,948 | **93.5% / 74.4%** | 4 / 4 | ✅ | — |
| DashScope `glm-5.4` ×1（冒煙） | — | 38.6% | — | ✅ | — |
| OpenRouter `z-ai/glm-5.3:free`（冒煙） | — | 30.3% | — | ✅ | **$0** |

**讀法**：
1. **對 inline：懶注入省 73.2%** —— 差距遠大於方差，穩。
2. **最硬的結論是「壓縮讓成本可預測」**：lazy 的變異係數 **10.1%**，B1 是 **52.9%** —— B1 完全被快取擺佈（命中率一掉到 55%，錢就從 10.6M 漲到 35.8M，**飄 3.4 倍**），而 lazy 因為發送量被封頂（末輪 `sent` 恆 ~5,042），恆定在 9M 上下。
3. **對 B1 均值便宜 66.7%**（9.05M vs 27.22M），**但 `t=2.18, df=2` 不顯著** —— B1 只有 3 個點、CV 52.9%，樣本撐不起結論。
4. **命中率不是省錢的來源**（lazy 89% vs B1 最高 95.6%）—— 省的是**發送量**，兩者獨立。
5. 原始 B1 的 95.6% 命中**可能是快取熱啟動的假象**（12-31 跑，前面剛跑過別的 run）；今天獨立重跑兩次都掉到 55%。
6. **跨價目成立**：換到 MiniMax（另一套單價），lazy 仍比 B1 **便宜 50.9%**（13,601,402 vs 27,676,948），
   命中率 **93.5% vs 74.4%** —— 機制是**未命中量差 4 倍**（44,768 vs 182,251），而未命中單價是命中的 50 倍。
   **兩個價目結構方向一致。**

**跑之前的閘門**：`experiments/quota_guard.py` —— 掃 `runs/*/events.jsonl` 累計每模型 token，與已知免費額度比對；**額度未知一律拒絕**（需顯式 `--limit` 才放行）。
額度**按單位分開**：`tokens` 類（如 glm 的 100 萬）直接與台賬相減；`credits` 類（如 MiMo 的 40 億 Credits）**不拿 token 硬除**，而是按價目表 `未命中×100 + 命中×2 + 輸出×200`、用 `api_usage.cached_tokens` **實算**（22,204,851 token 實為 3.9 億 Credits = **10%**，舊口徑那個 1% 作廢）；沒價目表的 credits 額度要 `--credits-per-token`，否則拒絕。
起因：把阿里百煉 `glm-5.4` 的 100 萬免費額度跑到 113%，超出部分無支付方式 → 帳號判欠費 → 全模型鎖死。

**限制**：lazy n=4、B1 n=3 · 單一任務集 · **價目結構 ×2**（MiMo + MiniMax，方向一致）· 模型 ×3（MiMo / MiniMax / glm-5.4）。450 輪下 inline 比 B1 貴 **2.57×**（未命中 83.2% 來自狀態卡尾巴）。**OpenRouter 免費模型已接通（$0），但免費層限流（HTTP 429，每日請求有上限），撐不住 200 輪；跨價目以 MiMo + MiniMax 兩個結構為準。**

**外部基準（LongMemEval，對標 billion-context 的 1500 題）** —— 詳見 [`benchmarks/longmemeval/`](benchmarks/longmemeval/)（資料不入倉，15 MB，**HuggingFace 直連不通，用鏡像 `hf-mirror.com` 下載**，指令在該目錄 README）：

| 階段 | 規模 | 結果 | 花費 |
|---|---|---|---|
| ① 管道冒煙 | 3 題 × 2 臂 | 6/6 有答案、壓縮 −89%；**GSA 臂錯 2** | ¥0.12 |
| ② 三臂對照 | 50 題 × 3 臂 | **base 76% / gsa@12000 62%（−44% tok）/ gsa@4000 52%（−85% tok）** | ≈¥1.7 |
| ③ oracle 全量 | 500 題 | 待跑 | ≈¥8.7 |
| ④ 標準 `s` 變體 | 500 題（每題 115K tok） | 待跑，**能對外橫比** | ≈¥47 |

> **階段②判定：預算太緊 + 結構問題，兩者都成立**（`4000→12000` 答對 +10pp；
> `12000→base` 仍差 14pp）。**曲線本身是證據**：壓縮率↑ → tokens↓ → 答對↓。
> ⚠️ 打分是**粗口徑**（正規化子字串 + 關鍵詞≥50%），官方 `evaluate_qa.py` 用 GPT-4 judge，
> **不能與 billion-context 的數字橫比**。

**證據與結論索引**（README 之外的詳細留檔，均在 [`provenance/`](provenance/)）：

| 檔案 | 內容 |
|---|---|
| [`当前结论.md`](provenance/2026-01-01-当前结论.md) | 實測總表 · 對外口徑 · **兩次額度事故**（§7 閘門 / §8 第二次欠費 846K 燒穿 ¥1） |
| [`价目表与成本口径.md`](provenance/2026-01-01-价目表与成本口径.md) | `100/2/200` 單價 · 元換算 · 複算腳本 · 5 個成本口徑缺口 |
| [`方差与测量修复.md`](provenance/2026-01-01-方差与测量修复.md) | 同配置方差 · **含一次「4 倍方差」的更正** · 三處測量修復 |
| [`机制评估-内核未交付.md`](provenance/2026-01-01-机制评估-内核未交付.md) | **四條結構性問題釘到行號**（外部評審留檔，非本倉庫結論） |
| [`同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md) | CMV / episodag / Memoria —— 快照節點+分支已是公共模式 |
| [`harness哈希链补录.md`](provenance/2026-01-01-harness哈希链补录.md) | 檔案雜湊↔git 提交映射 |
| [`README缺口清单-给WorkBuddy.md`](provenance/2026-01-01-README缺口清单-给WorkBuddy.md) | 本 README 的缺口與矛盾清單 |

**網路可達性（影響復現）**：
```text
國內通  DeepSeek · 通義/DashScope · 智譜 · Kimi · 豆包 · 百川 · 階躍 · MiniMax · MiMo
國外通  Anthropic · OpenRouter · Groq · Together
國外不通 OpenAI · Google Gemini · Mistral · HuggingFace（另：EdgeVPN 故障時更差）
```

**額度事故（兩次，均為 AI 跑超）**：
```text
第 1 次  排計畫漏算歷史 326K → glm-5.4 跑到 1,125,922/1,000,000（113%）→ 判欠費 → 全模型鎖死
第 2 次  閘門報「額度未知→放行」仍執行 → deepseek-v4.1 無免費額度，846K 燒穿使用者補的 ¥1 → 再鎖死
修復    quota_guard.py：額度未知一律拒絕，需顯式 --limit；見 §上方「跑之前的閘門」
```

---

## 5. 它不是什麼

**它不只是上下文壓縮工具**
- 實際是：壓縮只是可插拔的一環（宿主預設 / 外部實現 / 自帶）。GSA 管外圈：會話外殼、出口預算、雙欄位審計、狀態恢復；自己不做壓縮演算法。
- 如果你要的是那個：壓縮演算法本身，看 [RELATED_WORK.md](docs/RELATED_WORK.zh-TW.md) 裡的相鄰實現；機制對照見 §3.5。

**它不是“讓模型無損記住每個字”的神話**
- 實際是：摘要有損是物理事實。只承諾三件事：丟之前留指標、關鍵事實帶證據錨定、缺資料標 `MISSING`。
- 如果你要的是那個：逐字原文，`cold.jsonl` 保留著，但只能按指標、有上限地取回。

**它不是自動交易 / 自動支付 / 手機點按外掛**
- 實際是：不碰驗證碼、下單、支付、賬號憑據；威脅模型也不覆蓋這些。
- 如果你要的是那個：自動化執行不在範圍。

**它不是“堆多 Agent、向量庫、WAL/CAS/DAG 的 PPT 工程”**
- 實際是：這些被明確列為**目前不做研究方向**（不是永遠否定，只是現在不投入）；最小 harness 就是幾個 Python 檔案 + 資料，標準庫為主，`tiktoken` 可選。
- 為什麼現在不做：在真實 usage 還沒跑出來、單會話外殼還沒被黃金集驗證前，加這些東西只會把成本乘幾倍、把失敗藏得更深。它們各自是什麼、未來什麼時候值得碰，見下面的「遠景：那些被畫出來的餅」。

**遠景：那些被畫出來的餅**（目前都不做，先把它們講清楚）

- **多 SA（子代理）編排**：主 GSA 把“查資料 / 跑指令碼 / 整理一批檔案”這類限長子任務交給子代理，子代理只看得到被委託的那一小段，只回傳一個有上限的摘要（不回灌整段內部上下文）。好處是主上下文不被子任務細節汙染；代價是多一層失敗、費用和審計。現在只保留介面位置（契約 §7 子代理協議），不做實現。
- **向量庫**：把冷日誌/相簿摘要做 embedding，按語義相似度找回舊事實，解決“同義改寫查不到”。現在的替代是精確指標 + 關鍵詞檢索；向量庫的代價是額外依賴、索引漂移、召回不可解釋。等真實長會話證明“關鍵詞召回不夠用”再研究。
- **WAL（預寫日誌）**：先把操作寫進日誌再提交，崩潰後重放。GSA 目前用更輕的等價物：`cold/events/album` 追加日誌 + `w ≤ turn_done` 重放 + `state.json` 原子替換提交；單程序順序跑已夠。真正需要多寫者/高併發時才值得上完整 WAL。
- **CAS（內容定址儲存）**：按內容雜湊存物件（GSA 的 `images/blobs/<sha16>` 和 `evidence_hash` 已經是 CAS 的雛形）。完整的 CAS 是跨 run 去重、引用計數、GC；目前按 run 隔離、簡單直接，暫不抽公共庫。
- **DAG（有向無環圖）記憶**：把記憶做成可分支、可合併的版本圖（類似 git）。這正好是 §9「GSA 節點 / 臨時 GSA」的底層形態：主 GSA 是一條主線，臨時 GSA 從某個節點分叉，結束後不回寫。現在只是設計，先把“顯式開關 + 臨時隔離”做對，再談圖結構。

**它不是靠編造命中率與節省倍數製造熱度的倉庫**
- 實際是：**已有 10+ 個真實 API run**（MiMo 7 個 200/450 輪 + MiniMax 10 輪冒煙，見「目前實測狀態」）；mock 的數字全部標 `simulated` / `fixture`，不冒充實測。
- 如果你要的是那個：有數字背書的方案，等 real50 和黃金集。

**它不是現在就能裝上用的產品**
- 實際是：只有 Phase 0 的最小實驗 harness（`experiments/`，mock 模式跑通管道，9 個套件 156 條單測；**`dsh-plugin/` 已接入 DSH 並真跑**）+ 一個 5 個命令的 CLI（`run / status / verify / export / import`）；`src/` 未開始，`R_t` 是樁。
- 如果你要的是那個：生產可用的外殼還沒有，這是 Phase 1–3 的事。

**四個自查：這套東西是不是寫給你的？**

- 你正在做**本地長會話 / 跨宿主會話續接**，並且想要一個能逐輪審計的出口 → 是目標讀者；先讀 §3 與契約 §2，再 `cd experiments && python3 tests_p0.py`，以及 10 輪 mock smoke（命令見 [`experiments/README.md`](experiments/README.zh-TW.md)）。
- 你只想要**更省 token 的壓縮演算法** → 不該看這裡；GSA 不做壓縮，壓縮器是可插拔的一環。
- 你想要**裝上就能用的成品** → 還沒有；目前可交付的是 harness、協議、單測與演示 run。
- 你想要**安全沙箱 / 防對抗繞過** → 不在威脅模型內（見 §7）。

---

## 6. Roadmap

**Phase 0：最小可觀測出口**（現在）
- 目標：出站裁剪 + raw/sent 雙欄位 + 傳送前 Guard + 預算預留 + 手動狀態卡 + 匯出 / 恢復。
- 交付物：harness / CLI / 單測 / mock 演示 / **DSH 外掛**齊；**已有 10+ 個真實 API run**（見「目前實測狀態」）。
- 出口判據：5 條真實任務對照，落真實 API `usage`，產出第一張 `raw` vs `sent` 對賬表。

**Phase 1：單會話連續性**
- 目標：內部檢查點 / 壓縮（壓縮器可插拔，預設留樁）；狀態卡保留人格 / 關係 / 專案事實與證據指標。
- 現狀：單會話、壓縮門禁、斷點續跑已在 harness（mock 1000 輪）；真實模型未驗。
- 出口判據：長跑不斷代；壓縮能回本；重啟可恢復。

**Phase 2：記憶與恢復**
- 目標：冷日誌抽硬事實、摘要證據錨定、索引 / 備份 / 恢復、子代理限長回傳。
- 現狀：冷日誌回查 + 證據錨定已做（mock 4/4 vs 0/4 消融，快照 `experiments/runs_ablation/t1000_norecall`）；後台蒸餾、子代理未開始。
- 出口判據：金絲雀與冷日誌 probe 能回取；中斷可續、不重複扣費。

**Phase 3：工程外骨骼**
- 現狀：未開始。
- 目標：多適配器、黃金集迴歸（30–50 條長會話）、多 SA 編排（**目前不作研究方向**，先留介面）。
- 出口判據：僅在前置驗證透過後。

**發版門禁**：修完阻斷最小閉環的 P0 + 跑出真實 `usage`，即發 `v0.1-alpha`；不要求修完所有已知 bug。

**Phase 0 進展（2026-12-29，harness v1.8）**

- **跑的規模**：`experiments/` 在 mock 下跑通 10 / 50 / 1000 輪，以及 5 個圖片場景（9 / 5 / 126 / 127 / 127 輪）。
- **測試**：9 個測試套件共 **156 條**單測全過（`tests_p0` 74、`tests_cli` 8、`tests_image` 11、`tests_image_set` 8、`tests_image_album` 9、`tests_image_table` 12、`tests_image_cats` 10、`tests_quota` 13、`tests_foldsum` 8）。
- **快照**：`runs/` 共 **28 個目錄**，其中 **24 個有狀態 run 的 `cli verify` 23 個 13/13**（唯一 FAIL 是 `real200_lazy` 的歷史 T10，檢查正確抓到）；`strict350` 第 1 輪停發、**沒有 `state.json`，不計入 verify**。
- **verify 口徑**：13 條裡（lazy 模式 14），第 7 條（真實 provider 的 `cached_tokens` 非 MISSING）在 mock 下為空過；無圖 run 的第 10/11 條、無 `rebuild` 輪 run 的第 5 條也為空過（口徑見 `experiments/README.md`）。**N/N 不等於每條都在該 run 上被實質觸發。**
- **消融快照**：`experiments/runs_ablation/t1000_norecall` 單獨存放（verify 13/13，不混入 `runs/` 主清單）。
- **入口**：`experiments/cli.py`，命令為 `run / status / verify / export / import`。
- **快照口徑**：`smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` 與 `runs_ablation/t1000_norecall` 由當前 harness（`619f3b653a317464`）重跑；`albumdemo`（v1.5）與 `gcdemo`（v1.6）是**歷史快照、未重跑**（舊佈局，verify 走相容路徑），不要拿當前口徑的 t1000 與這兩個舊 run 橫向對比。

**版本做過的改動（全部 mock 證據）**

- **v1.1–v1.2**：做了 4 個 P0——經濟學門禁與狀態卡硬預算、真實 usage 對賬、冷日誌回查、Guard 降級出口；另補了 AB 字首連續性、滾動視窗標定、cached 多供應商對映、回查硬上限與 untrusted 標記、cap 升級硬頂、狀態卡 `fact_id / evidence_hash` 錨定 + 拒入、單寫鎖與崩潰恢復、`--tokenizer tiktoken`、冷日誌專屬 probe 與 `--recall-max-tokens 0` 消融。證據：`tests_p0.py`；`tight500` / `t50` / `t1000` / `strict350`。
- **v1.2.1**：曾加 `--provider mimo` 預設；**v1.8 起已退役**，在 `mock` 之外統一為 `openai / anthropic` 兩個通用協議預設（MiMo 等相容端點用 `--provider openai` + 環境變數照常接）。證據：未發過真實請求。
- **v1.3–v1.5**：圖片：原圖不進請求、摘要常駐（v1.3）→ 同輪多圖合成有界圖片集（v1.4）→ 相簿常駐磁碟 + `image_find` 找回（v1.5）。證據：`tests_image` 11 / `tests_image_set` 8 / `tests_image_album` 9；`imgdemo` / `setdemo` / `albumdemo`。
- **v1.6–v1.7**：相簿有界：語義表落盤不進上下文、熱區 64、原圖 96 + 按表轉述（v1.6）→ 表按 `cat` 分類分區、先目錄再讀單類（v1.7）。完整說明見下面「你的圖片去了哪裡？」一節。證據：`tests_image_table` 11 / `tests_image_cats` 10；`gcdemo` / `catsdemo`。
- **v1.8**：provider 預設改為 OpenAI Chat Completions + Anthropic Messages（`openai / anthropic`，usage 歸一、cached 欄位對映保留）；相簿新增 `--album-purge-mode archive`（超快取原圖移入 `images/archive/` 不刪，可回看/可匯出）；補重啟首輪連續性測試、歸檔測試與文件。證據：`tests_p0` 61 條、`tests_image_table` 12 條；9 個有狀態 run 複驗 11/11（`strict350` 無 `state.json` 不計）。

**千輪模擬是怎麼做的**（`experiments/gen_tasks.py` + `harness.py`）

1. **造題**：固定種子生成 1000 輪單一長期專案（伺服器遷移臺賬），每行一輪 JSON：`{turn, kind, text, ...}`。其中有 5 條金絲雀埋點（T1 備份目錄、T20 埠、T100 聯絡人、T300 回滾視窗、T500 凍結日），5 個金絲雀查詢輪（**T10/110/310/600/1000**，查詢輪都在對應埋點之後：T110 晚於 T100、T310 晚於 T300，不會同輪既寫卡又作答），4 個冷日誌 probe（T450/700/850/950，問的是早被摺疊、只在 `cold.jsonl` 的舊臺賬編號），其餘是 10 類臺賬欄位迴圈（web 節點、備份任務、nginx 埠……每輪編號唯一）。生成器同時寫 `canary.json`（含 `tasks_sha256`），題目改動即驗出來。
2. **跑**：`harness.py` 用同一個主迴圈跑 mock provider：`call_mock` 不呼叫任何 API，按本輪實際拿到的片段（狀態卡 / 回查塊）回顯答案；`usage` 由本地估算得出（`usage_source=simulated`），`cached_tokens` 恆 `None`（MISSING）。所以它測的是**管道與賬本**，不是模型能力。
3. **驗**：每題都落 `events.jsonl`（逐輪 `raw/sent/limit/folds/ab_continuity/recall/probe`）與 `state.json`；`cli verify` 13 條檢查是否超限、是否只在壓縮輪 rebuild、金絲雀是否錨定、圖片/相簿賬本是否一致。
4. **對照**：`t1000` 1000 輪裡：**摺疊 1994 條、379 次壓縮事件**；`extend` **620** 次、`rebuild` **375** 次（另有 1 次 first、4 次 same）；最大 `sent` **694/727**；冷日誌 probe 開啟注入 4/4 命中、`--recall-max-tokens 0` 時 0/4（快照 `experiments/runs_ablation/t1000_norecall`）。**這些全是模擬數字，不是真實 API 證據。**

**下一步是 real50**：在此之前本倉庫沒有任何真實 API 數字，`cached` 與 `api_prompt_tokens` 一律記 MISSING。對照、指標與通過門檻已預註冊在 [docs/REAL50_PREREG.md](docs/REAL50_PREREG.zh-TW.md)（寫於跑真實 key 之前，外部截圖只作參考案例、不得當 GSA 成績）。

---

## 你的圖片去了哪裡？

<h1 align="center">0 位元組</h1>

<p align="center"><sub>每次主對話文字請求裡攜帶的原圖位元組</sub></p>

一張圖進來之後，系統裡只留下三樣東西：**磁碟上的一份原圖 blob**、**上下文裡的一行文字摘要**、**相簿表裡的一行記錄**。原圖只在兩個時刻被真正看一眼：生成摘要時，以及模型明確要求回看時——此後每一次請求帶的是文字，不是畫素。

### 一張圖是怎麼走的

```text
原圖 ── sha256 ──▶ images/blobs/<sha16>.png        磁碟常駐，位元組永不進請求
        │
        ├─ ① 摘要 ─────▶ 本輪 D0 與後續 history     一行文字，≤ 80 tokens
        ├─ ② 同輪 ≥2 張 ▶ 圖片集 set-<n>             一個塊 ≤ 200 tokens，最多展開 8 張
        └─ ③ 入庫 ─────▶ album/<cat>.tsv 一行        磁碟賬本，不進上下文

模型按需調取（宿主側工具，不佔 A 段前綴、不改 TOOLS）：
  image_find(mode="cats")            → 分類目錄：每類一行，≤ 120 tokens，不讀分區
  image_find(cat="发布", query="…")  → 只打開 發布.tsv 檢索，命中塊 ≤ 160 tokens
  image_probe(id)                    → 原圖在盤：細讀原圖；已清理：按表行轉述
                                       兩種都是 ≤ 200 tokens、整 run ≤ 8 次、用完即棄
```

**這裡的“摘要”是誰寫的？**——不是 harness 另寫一套總結：mock 模式用任務裡的 `caption`（`summary_source="fixture"`，明說不是模型）；真實模式在收圖那一刻呼叫視覺模型（`call_vision`）生成 ≤80 tokens 的文字摘要（`summary_source="vision"`）。模型本來能看圖，但原圖不可能每輪重發——把“模型這次看圖得到的結論”快取成文字，才是每輪只帶 0 位元組原圖的前提；需要看細節時再用 `image_probe` 讓模型重新看原圖。兩步不重複：摘要負責“記得有這張圖 + 關鍵事實”，細讀負責“現在回答這個具體問題”。

### 每一步的硬上限

**收圖**：不佔 token。落盤 `images/blobs/<sha16>.<ext>`（同圖只存一份，重傳認回原編號）。

**摘要**：進上下文 `[圖片摘要·文字版·原圖未隨請求傳送] [img-1] att://<sha12>` + 摘要。上限 ≤ 80 tokens。落盤：隨本輪進 `history`；記錄進 `state.images`。

**圖片集**：整行摘要 → 放不下退成 `[id] att://<sha12>` → 再放不下只計 `…餘下 k 張`。上限：整塊 ≤ 200 tokens、最多展開 8 張。落盤：成員全部入賬，未展開的照樣能按 id 回看。

**相簿表**：不進上下文（0 tokens）。落盤 `album/<cat>.tsv` + 每類一行的 `album/_index.tsv`。

**image_find**：命中的少數幾行，僅本輪。上限：目錄 ≤ 120；命中塊 ≤ 160（top-5），單行 ≤ 30。落盤：不寫 history / cold / 狀態卡，下一輪即消失。

**image_probe**：原圖細讀，或表行轉述，僅本輪。上限：≤ 200 tokens（且 ≤ 本輪餘量）；整 run ≤ 8 次。落盤：不寫回任何歷史。

**一次主對話請求裡到底帶什麼**（`[A 穩定前綴] [B 已提交歷史] [D0 本輪輸入 + 摘要] [C 狀態卡]`）：原圖位元組 **0**（每個事件 `images.bytes_sent` 恆為 0，專指主對話文字請求）；狀態卡裡 **0 條** `att://`；語義表 **0 行**——只有 `image_find` 那一輪，命中的那幾行才以有界塊出現在 D 裡。

**視覺呼叫是另外的請求，單獨記賬**：真實模式下收圖摘要（`summarize_image`）和 `image_probe` 細讀會呼叫視覺模型，這兩次呼叫**必然帶圖片位元組**，但它們是獨立 HTTP 請求，不經過主對話出口裁剪：圖片位元組與本次 usage 記在事件 `vision{calls, image_bytes, prompt_tokens, completion_tokens, total_tokens}` 與累計 `state.totals.vision_*`，**不混入主對話的 `sent_tokens` / `cap` / `usage` / `--budget-tokens`**。**`--budget-tokens` 是主對話預算，不是總預算**：它只累計主對話成功響應 usage。視覺呼叫有獨立次數帽（每張新圖摘要 1 次，同圖去重不重調；原圖細讀整 run ≤ `--image-max-views`，預設 8；發起即佔名額）和獨立賬 `vision{}` / `totals.vision_*`，按平臺視覺價目另算；真實跑的報告必須把主對話與 `totals.vision_total_tokens` 分列並給出合計，當前沒有 token 級視覺硬帽（`--vision-budget-tokens` 未實現，圖量大時再補）。mock 下這兩步讀 fixture caption / `image_detail`，`vision.calls=0`；真實視覺分支尚未跑過。

**計數口徑**：`totals.image_views` 是**發起**回看次數（含失敗嘗試），`vision.calls` 是**成功**呼叫視覺模型次數；真實模式下失敗嘗試會讓 `image_views > vision.calls`，屬預期，不是賬本矛盾。

### 相簿越攢越大，為什麼不爆

**機制一：語義表是唯一賬本**
- 數值：一圖一行：`編號 / id / sha / 標籤 / 摘要 / 狀態`。
- 效果：不進 A/B/狀態卡/D0；每輪只追加變化行，單類資料行超過 `max(50, 2×該類有效行)` 才整類壓實重寫。

**機制二：熱區**
- 數值：最近 **64** 條。
- 效果：`state.images` 恆定 ≤ 64 條（≈ 29 KB），`state.json` 不再隨相簿張數線性增長。

**機制三：原圖快取**
- 數值：最近 **96** 張。
- 效果：更老的原圖預設刪掉、**保留表行**（狀態 `purged`）；也可用 `--album-purge-mode archive` 改為移入 `images/archive/`（不刪原圖，回看可讀歸檔）。釋放磁碟 vs 保原圖，是一個顯式選擇（見 §10.5）。

**機制四：分類分區**
- 數值：值班 / 告警 / 釋出 / 監控 / 其他。
- 效果：先 `mode=cats` 看目錄（每類一行），再 `cat=<類>` **只開啟那一個分區檔案**；`rows_scanned` 只計該類。

舊版本 run 相容：v1.6 的單表 `album.tsv` 續跑時自動遷成分區（舊檔案留作 `album_legacy.tsv`），v1.5 只有 `state.images` 的舊 run 也自動遷表；無表的舊快照 `verify` 仍 13/13。

### 示例：三張圖（mock fixture）

下面三張圖逐張放大顯示（不再三列擠在一行；頁面窄時自動縮到容器寬度，不需要橫向滑動）：

<p align="center"><img src="experiments/data/images/img1.png" width="480" alt="監控面板 img1.png"></p>

<p align="center"><sub>監控面板 <code>img1.png</code>：摘要「監控面板截圖：3 條告警，編號 ALT-77，回滾視窗 48h」；<code>image_probe</code> 回看 →「第三行按鈕文字：rollback（回滾）」</sub></p>

<p align="center"><img src="experiments/data/images/img2.png" width="480" alt="釋出單 img2.png"></p>

<p align="center"><sub>釋出單 <code>img2.png</code>：摘要「釋出單截圖：版本 v2.3.1，狀態 待審批，視窗 11-30」；<code>image_probe</code> 回看 →「狀態：pending（待審批）」</sub></p>

<p align="center"><img src="experiments/data/images/img3.png" width="480" alt="值班表 img3.png"></p>

<p align="center"><sub>值班表 <code>img3.png</code>：摘要「值班表截圖：主值班 ops-7，備份 ops-9，視窗 11-30」；圖片集 <code>set-1</code> 裡 <code>image_probe</code> 回看 →「backup：ops-9（備份）」</sub></p>

三張一起上傳時合成圖片集 `set-1`（見 `runs/setdemo`，整塊 130/200 tokens）。

### 實測（mock fixture，cap 800；分數為 `sent/limit`，cap=800 時 `limit=727`）

**imgdemo**（9 輪，單圖摘要 + 2 次回看 + 同圖去重）：原圖回看 2 次、同圖只佔一個編號；最大 sent 494/727。

**setdemo**（5 輪，一次 3 張 → `set-1`）：圖片集塊 130/200 tokens；最大 sent 410/727。

**albumdemo**（126 輪，v1.5 相簿快照）：120 張 + 4 次檢索查詢（3 次命中、1 次查不到）+ 1 次回看；狀態卡 0 條 `att://`；最大 sent 698/727；`AB-097`→`img-97`（106/160）、`#42`→`img-42`（107/160）、`回滚窗口 48h` 命中 5 展開 2（155/160）、`火星探测计划` 查不到。

**gcdemo**（127 輪，v1.6 單表快照，verify 走舊佈局相容）：120 行；熱區 64 / 冷 32 / 清原圖 24；表 200 資料行 46.7 KB；原圖 96 張 18.1 KB；`state.json` 75.8 KB（`images` 28.8 KB，v1.5 為 45.4 KB）；最大 sent 714/727；T127 已清理的 `img-1` 走表轉述 120/200 tokens。

**catsdemo**（127 輪，v1.7 分類分區：3 類）：釋出 50 / 值班 45 / 告警 25；T121 目錄 99/120（`rows_scanned=0`）、T122 值班 159/160（掃 45）、T123 釋出 156/160（掃 50）、T124 告警最近 124/160（掃 25）、T125 全庫 141/160（分佈 3 類）；最大 sent 671/727；`state.json` 77.9 KB（`images` 29.0 KB）；`album/` 3 個分區 + 索引共 48.4 KB（索引 178 B；資料行 200）。

### 邊界（不能吹的部分）

- **全是 mock**：摘要與細讀來自任務裡的 `caption` / `image_detail`（`summary_source="fixture"`），不是視覺模型認出來的；真實視覺分支（`--provider openai|anthropic`）只寫了請求構造與獨立記賬欄位（`images.vision` / `totals.vision_*`），沒跑過。上面的“0 位元組”指主對話文字請求的賬本保證（`images.bytes_sent`），視覺呼叫本身另記；真實 API 尚未實測。
- **檢索是關鍵詞不是語義**：`keys` 與 `image_find` 用確定性關鍵詞打分（ASCII 詞 + 中文二元組，編號串精確命中加分），同義改寫查不到；`cat` 按規則先命中先得，不是聚類，分錯不會自動糾正（仍可全庫檢索）。
- **表只增不刪**：沒有刪圖 / 歸檔介面；原圖預設有上限（96，超出預設刪；`--album-purge-mode archive` 則是移入歸檔目錄）；表行一直保留。
- **刪了原圖只剩一行**：預設 `delete` 模式下 `purged` 行只能按摘要轉述，回答不了摘要之外的細節；要保細節就用 `archive` 模式。
- **表格不存原圖**：見 §10.6——表是文字賬本，存的是 `sha256` 與 `blob` 指標，不是畫素。
- 細節、引數、事件欄位與每一條測試的斷言見 [`experiments/README.md`](experiments/README.zh-TW.md) 與協議 [A.10–A.14](docs/THOUSAND_TURN_PROTOCOL.zh-TW.md)。

---

## 7. 已知邊界（誠實宣告）

**模型物理極限**
- 邊界：單次視窗有物理上限；“聊一輩子”靠的是外接記憶和內部檢查點，不是無限輸入。摘要與壓縮必然有損，上下文越長越容易注意力稀釋、出幻覺。
- 現在怎麼處理：狀態卡只收帶證據的硬事實（證據錨定），缺的靠冷日誌按需回查兜底；摘要只抽硬事實、模型只潤色；不承諾零失誤，後續靠黃金集與長跑持續測。

**資料口徑**
- 邊界：目前**沒有任何真實 API 數字**。mock 的 `usage` 是估算（`usage_source=simulated`），`cached_tokens` 與 `api_prompt_tokens` 一律 `MISSING`——所以“省不省錢、快取命中多少”現在都不能說。
- 現在怎麼處理：報告和文件裡 mock 數字一律標 `simulated` / `fixture`；真實結論只認 `api_usage`；算不出的欄位（如 `deviation_pct`）留空，不填 0。

**實驗規模**
- 邊界：跑過的最大規模是 1000 輪純文字、127 輪相簿（120 張小圖）；沒跑過 2000 張圖、真實截圖、多工具或長工具輸出。
- 現在怎麼處理：每個上限都是 CLI 引數，關鍵值逐輪寫進事件或 state（`cap / limit`、`state.album.hot_max / keep_blobs` 等）；不把 mock 規模當成生產容量。

**威脅模型**
- 邊界：V1 只防自家程式碼 bug、誤配置和異常回退；**不防**惡意外掛 / 子程序繞過，也不防對抗級攻擊；沒有系統級沙箱。
- 現在怎麼處理：不宣稱“安全隔離”，純使用者態；路徑白名單、TOCTOU 等寫入契約已寫，部分尚未實現。

**實現進度**
- 邊界：程式碼目前只有 `experiments/` 的 harness 與 CLI；`src/` 適配器、後台摘要、子代理協議、黃金集都還沒開始；工具尾 `R_t` 是樁（`R_TAIL_EST=0`）；`prefix_hash` 只雜湊 SYSTEM + 工具表，尚未併入 `model_profile` / `adapter_version`，換模型不會觸發 `prefix_changed`。
- **狀態卡是正則截斷，不是摘要**：`fold_line` 抽「編號 XXX」，抽不到就**截原文前 32 字**。這在 `gen_tasks.py` 那種「編號 / 路徑 / 埠 / 數字」高度規整的**合成帳本**上能跑，換成真實對話裡的決定、理由、約束、人物關係，**32 字截斷留不住可用事實**。而 156 條單測與 1000 輪全部壓在**同一個任務生成器**上 —— **記憶有效性的證據面比數字窄得多**。
- **經濟學門禁依賴一個現實裡不存在的量**：`remaining = max(1, a.turns - turn)` 取的是**實驗預設的總輪數**。而 GSA 的目標是「一個會話聊一輩子」—— **真實使用沒有已知終點，這個門禁在生產裡算不出來**。另 `--cache-discount` 預設 `0.1` 與價目表實測 `r = 2/100 = 0.02` 不是同一口徑；`R_TAIL_EST = 0` 工具尾仍是樁，接上後預算鏈要重算。
- 現在怎麼處理：契約 §11 / §12 的規劃與現狀分開寫；`verify` 只查已有 run 的賬本一致性，不代表功能完備。

**外部共存**
- 邊界：某些壓縮實現是獨佔式的，或在檢測到別家時讓位；GSA 沒在目標宿主實測共存前**不宣稱相容**。
- 現在怎麼處理：契約 §2.4 寫死“模式二選一”；[RELATED_WORK.md](docs/RELATED_WORK.zh-TW.md) 只記 2026-12-28 快照的公開事實。

**自檢範圍**
- 邊界：`cli verify` 的 13 條查的是賬本一致性（超限、字首、錨定、圖片、相簿等），不證明回答正確，也不替代真實任務評測；mock 下第 7 條、無圖或無 `rebuild` 輪的部分條目仍為空過（N/N ≠ 每條都被實質觸發）。
- 現在怎麼處理：真實 `usage` 的 real50 與後續黃金集才算驗收；probe 的 `in_answer` 只查事實串是否出現，仍需人工看 `answer_excerpt`。

**依賴與執行**
- 邊界：純 Python 3 標準庫（`tiktoken` 可選，沒裝自動 SKIP）；除真實 provider 呼叫外不聯網；只在 Linux 沙盒裡跑過，未做跨平臺驗證。
- 現在怎麼處理：單機順序跑——單寫鎖只擋併發寫者，不防多程序“讀-改-寫”競爭（Known Bug 6）；要併發寫先補樂觀版本號，跨平臺另驗。

### 它會不會在千輪裡突然失效？

不能承諾“絕對零故障”（磁碟壞了、依賴 bug、上游 API 錯誤都可能發生）；能承諾的是**失效形態是“停”而不是“偷偷全量發”**，以及單次故障的最大損失有上界：

- **不會靜默超發**：每輪傳送前 `sent_est ≤ limit` 是硬閘；剪不動就 `guard_blocked` 停，不退回完整歷史。
- **不會用錯字首**：`prefix_hash` 不匹配直接停（`prefix_changed`），不會拿新字首冒舊快取。
- **崩潰只丟當前一輪**：寫序是 `cold → events → 原圖刪/移 → state.json`（`album` 表先落盤，`state.json` 原子替換才是提交點）；啟動 `recover()` 丟掉未提交行與 `.tmp` 殘留，保留 `guard_ok=false` 停發審計事件；它依 `totals.folds` 對齊 `cold.jsonl`，對齊 `album/` 未提交分區並重建索引，記 `recovery.jsonl`，狀態仍是上一輪完整提交。
- **重啟後第一輪不炸快取**：`state.json` 裡存著 `last_ab` 與 `prefix_hash`；重啟後重建同一個凍結 A，第一輪請求是 `A+B+D+C`，與上輪 `A+B` 是延長關係（`ab_continuity=extend`），不會把整段歷史重新全價發一遍。若重啟時改了 System Prompt / 工具表 → `prefix_changed` 停，而不是默默換字首。當前 `prefix_hash` 尚未包含模型，換模型不會自動停發，必須顯式交接。`tests_cli.py` 的匯出/匯入/續跑用例已斷言這一條。
- **自檢可複核**：`cli verify` 13 條（lazy 14）+ 156 條單測；真實長跑前先 `export` 一份快照，壞了可回滾。
- **仍缺的**：啟動前 `doctor` 自檢、執行時 watchdogs、磁碟損壞冗餘；這些是後續要補的，當前靠“停 + 快照 + verify”兜底。

**已知 bug 快照（不阻塞 real50，按編號遞增；逐條見 [`experiments/README.md`](experiments/README.zh-TW.md) Known Bugs 1–13）：**

1. probe 作答只記 `in_answer`、未自動評分，需人工看 `answer_excerpt`。
2. mock 不模擬快取，`cached_tokens` 恆 `MISSING`，快取命中只能在 real50 看。
3. 重試 / 失敗請求只記次數、未入預算，實際成本可能高於報告累計值。
4. 工具尾 `R_t` 未實現（當前無工具呼叫）；接工具時必須納入 `sent_now` / Guard。
5. 錨定只覆蓋“入卡”，缺“模型提案改卡”輸入通道，mock 下 `card_rejected` 恆 0。
6. 單寫鎖不防多程序“讀-改-寫”競爭（無樂觀版本號），單程序順序跑夠用。
7. 真實視覺分支只寫了請求構造與獨立記賬（`images.vision` / `totals.vision_*`），尚未跑過。
8. 細讀不快取（每次 `image_probe` 重新讀，受 8 次上限約束）；摘要錯字隨文字進 B。
9. 圖片集只按同輪合併；未展開成員只有 id + 指標，跨輪不自動歸集。
10. 相簿檢索是關鍵詞不是語義（無向量、無同義改寫），top-k 外命中不出現。
11. 表只增不刪（無刪圖 / 忘掉介面）、表轉述只有一句摘要；原圖可歸檔但表行不刪。
12. 分類是規則不是聚類（關鍵詞先命中先得），目錄 120 tokens / 8 類，類多會截斷。
13. 歸檔模式預設關閉（預設仍 `delete`），archive 不壓縮、不解壓縮，磁碟隨原圖總數增長。

---

## 8. 設計宣言

模型只是腦子，不是永久資料庫。
記憶、裁剪、狀態、恢復和審計，必須是系統。

一個會話聊到底；每次請求有邊界；每個結論有證據。

三條不妥協的承諾：

- 每次傳送前的上限是可計算的，不是“大概夠”；
- 每條長期記憶都能追到原始證據，追不到就不收；
- 每次降級、重試、超限都被記賬，寧可停下也不靜默糊弄。

**這些句子在程式碼裡的落點：**

**模型只是腦子，不是永久資料庫**
- 落點：記憶分三層：熱上下文 / 狀態卡 + 摘要 / 冷日誌；狀態卡只收帶證據的硬事實。
- 怎麼查：`verify` 第 9 條（卡行都有 `fact_id` / `evidence_hash` 錨點）、`card_rejected`。

**記憶、裁剪、狀態、恢復、審計必須是系統**
- 落點：摘錄、回查、索引、匯出、恢復都是 harness 的顯式步驟，不靠“模型自己記住”。
- 怎麼查：`export → import` 往返後 `verify` 仍 13/13。

**一個會話聊到底**
- 落點：單一 `conversation_id`；壓縮、冷熱切換都在內部發生。
- 怎麼查：`verify` 第 3 條；`t1000` 1000 輪全程同一個 id。

**每次請求有邊界**
- 落點：`sent_tokens ≤ limit`；`cap_hard` / `econ_gate` / Guard 三重閘。
- 怎麼查：`verify` 第 4 條；`t1000` 最大 694/727。

**每個結論有證據**
- 落點：`fact_id + evidence_hash` 錨定；回查片段包 `<retrieved_log>` 標 untrusted；缺資料標 `MISSING`。
- 怎麼查：`verify` 第 9 條；mock 的 `api_prompt_tokens` 恆為 null。

**上限可計算**
- 落點：`limit = cap / max(1+margin, calib.max_ratio)`，`soft = 0.75·limit`、`low = 0.55·limit`。
- 怎麼查：事件逐輪記 `cap / limit / sent_tokens / raw_tokens`。

**追不到就不收**
- 落點：證據不在賬的卡行拒絕寫入，計入 `card_rejected`。
- 怎麼查：`tests_p0.py` 錨定 5 條。

**寧可停下不糊弄**
- 落點：`--degrade stop` 下字首變化或配置不可行直接停。
- 怎麼查：`strict350` 第 1 輪停發（`need_cap=377`）；`prefix_changed` 直接 `stop`。

---

## 9. 顯式開關、臨時 GSA 與出錯提示（設計，尚未實現）

有人用 GSA 是為了省 token、保連續；也有人**就是不想讓任何層替自己裁剪/記錄**（私人對話、隱私類內容、只想要原樣直連）。GSA 不做內容審查，也不該偷偷攔截——所以預設尊重“不啟用”，但要給想用的人一個顯式入口，以及出錯時的體面出口。

> **手滑關閉，害怕直接崩潰？放輕鬆，it's ok，GSA 只認最終狀態的。**

**9.1 顯式開關（opt-in）**
- 安裝/首次接入時，由**使用 GSA 的 Agent 主動問一次**：“是否在這個客戶端啟用 GSA？”。使用者點“不啟用”→ 客戶端按原樣工作，GSA 不注入 system、不記錄、不裁剪。
- 開關與壓縮等系統工具放在**同一頁**（“系統工具 / 上下文設定”那類頁面），隨時可關；關掉即回到未啟用行為，已產生的本地狀態保留但不繼續寫。
- **取消/關閉前的警告彈窗**：對話進行中（已產生 GSA 狀態或快取）點關閉時，必須先彈窗警告“可能導致快取爆炸”，再讓使用者確認。原因寫清楚：關閉後不再裁剪，後續輪次回到全量上下文，輸入會一路回漲；重新開啟時前綴（system/工具表注入）變化，原有前綴快取整體失效、需按全價重建一次。彈窗只給兩個選擇：**「保持啟用（預設）」** / **「確認關閉（僅本次工作階段，不再寫狀態）」**。點關閉、按 Esc、點遮罩或逾時一律按“保持啟用”處理，絕不預設關閉；同一工作階段確認一次後不再重複彈；選擇寫入事件（`gsa_disabled`，含 `user_confirm`、`reason`）供稽核。無頭/自動化模式**禁彈窗**：拒絕關閉並記日誌（非零退出），不允許靜默關閉。
- **手滑與生效時點**：點「關閉」只打開警告彈窗，開關狀態不變；只有點「確認關閉」且彈窗關閉的那一刻才真正切換。**本輪是否走 GSA，由該輪傳送前讀取到的最終開關狀態單點決定**：最終仍是啟用（未確認、取消、Esc、遮罩、逾時）→ 本輪照常走 GSA，手滑不算數；最終確為關閉 → 本輪按未啟用行為直發（不注入、不裁剪、不記錄，事件標 `gsa: off`），既有本地狀態保留；同一輪內不因中途切換改道。若本輪 GSA 請求已按啟用狀態發出，關閉不追回本輪（已發出請求無法撤回），本輪按原路徑完成，從下一輪起生效；重新開啟同理，下一輪按最新最終狀態恢復 GSA。取消彈窗不寫 `gsa_disabled`，如需稽核可另記 `gsa_disable_cancelled`。
- 從未啟用過、或本工作階段尚無任何 GSA 狀態時可免彈窗——本來就沒有可失效的快取與狀態。
- 與“取消本輪請求”區分：終止已發出的請求走 `docs/V1_CONTRACT.md` §7 的取消傳播（停後續步驟與重試）；關閉 GSA 開關是本節這條彈窗。
- 不進“首次必彈”的強制引導；不在使用者拒絕後反覆勸說。預設狀態是關閉（或由宿主顯式選擇），不是靜默開啟。
  > **兩層別混（2026-01-02 澄清）**：上面這句是**產品層（§9）的設計目標，尚未實現**；
  > **實驗 harness 目前預設 `--gsa on`**，而且**故意如此** —— `tests_cli.py::test_gsa_switch_off`
  > 斷言 `gsa_enabled is True`，理由是「否則既有快照全不可比」（`state.json` 已記錄該欄位，
  > 改預設會讓全部 run 快照失去可比性）。
  > 要把產品層的「預設關」落到 harness，必須先給出**存量快照的遷移方案**，
  > 不是改一個預設值就完。
- 目的：把“用不用 GSA”變成使用者可見的選擇，而不是靠某條預設規則替使用者決定。

**9.2 臨時 GSA**
- 從一個主 GSA 的**只讀記憶快照**啟動：預設繼承主 GSA 的記憶（狀態卡/相簿/冷日誌可讀）。
- 臨時 GSA 執行在獨立的 run 目錄/名稱空間裡；它產生的對話、狀態卡修改、相簿新增**預設不併回主 GSA**；結束時可整體丟棄。
- 使用者顯式選擇“保留這段”時，才把臨時 run 匯出為獨立快照或按合併規則併入（預設不自動合併，避免汙染主記憶）。

**9.3 GSA 節點（記憶節點）**
- 主 GSA 在關鍵輪次可打一個**節點**：`{node_id, turn, prefix_hash, card_snapshot, album_index_ref, created_at}`，只讀、不可變（類似 git commit）。
- 臨時 GSA 建立時可選“從哪個節點分出”：從該節點的狀態卡 + 相簿索引啟動，形成樹狀分支；主 GSA 不受分支影響。
- 回到主 GSA 就是回主節點；臨時分支要麼丟棄，要麼另存為獨立節點。底層形態就是 §5 說的 DAG 記憶，但現在只做“顯式分支 + 預設不回寫”，先不上複雜圖資料庫。

**9.4 出錯時顯式彈窗：可以做，但彈窗本身必須 fail-safe**
- 觸發：Guard `blocked` / `prefix_changed` / `cap_too_tight_for_compaction` / 狀態損壞等導致 GSA 沒法正常裁剪時，先**停止傳送**，再彈一個非阻斷提示。
- 內容：一句話原因 + 兩個選擇——**「停止並儲存診斷（預設）」** / **「本次跳過 GSA 直發（僅本輪，明確標為未治理）」**；不需要第三個按鈕。
- 彈窗自身的坑（已知的“自古彈窗問題多”）：
  - 超時預設 = 停止，絕不能預設“繼續直發”；
  - 同一錯誤指紋只彈一次（避免死迴圈彈窗），失敗詳情寫本地日誌；
  - 彈窗失敗/崩潰時不能放行：退回“停 + 寫日誌”，而不是裸發；
  - 無頭/自動化/批處理模式**禁彈窗**，改為非零退出碼 + 日誌；
  - 彈窗只做“告知 + 選擇”，不承載業務邏輯；選擇結果寫進事件（`user_override`），便於審計。
- 關閉 GSA 的警告彈窗（§9.1）共用同一套 fail-safe 規則：預設按鈕是安全項（保持啟用）、點關閉/Esc/逾時/彈窗故障一律不關閉、無頭模式禁彈窗；它只警告“可能導致快取爆炸”並確認，不替使用者做別的決定。
- 現狀：未實現；當前 `--degrade stop` 等價於“無彈窗版：直接停並退出”。

---

## 10. 常見追問（FAQ）

### 10.1 Fail-Closed 到底什麼意思？
就是“出錯時選擇關閉/拒絕”，而不是“出錯時放行”。例如：本地估算發現這輪無論如何都會超過上限、或者字首 hash 變了——GSA 就**不傳送**這次請求，記錄 `guard_ok:false` 與原因並退出；不會“先發出去再說”。反義 Fail-Open 是“出錯也照發”。程式碼裡的 `--degrade stop` 就是嚴格 Fail-Closed；`prefix_changed` 直接 `stop` 是它最硬的體現。

### 10.2 重啟後第一輪會不會把快取炸掉？
不會（前提是沒換字首）。重啟只從 `state.json` 讀回狀態：`turn_done`、`history`（B）、`state_card`、`last_ab`、`prefix_hash`、`calib` 都在；重建的凍結 A 與上輪逐位元組相同，第一輪請求是 `A + B + D + C`，對上輪 `A + B` 是 `extend`。如果重啟時改了 System Prompt / 工具表，`prefix_hash` 不匹配 → 直接 `prefix_changed` 停發，而不是用新字首悄悄重算。注意：當前 `prefix_hash` 不含模型，換模型不會自動觸發停發，需顯式交接。測試：`tests_cli.py` 的 `test_export_import_roundtrip_and_resume` 斷言恢復後 T7 的 `ab_continuity == "extend"` 且 `prefix_hash` 與 T6 相同。

### 10.3 為什麼這一套裡還是有壓縮？只讀 50 輪 + 狀態卡不就夠了嗎？
見 §3.3 末尾：GSA 沒有固定 50 輪視窗，B 會隨輪數一直長；“只讀少量輪次”是壓縮後的結果，不是自動狀態。50 輪只是 real50 的測試長度（`t50` 裡也觸發了 8 次壓縮事件）。壓縮做的是“把舊輪次變成狀態卡事實 + 冷日誌指標”，讓下一次請求真的短下來。

### 10.4 為什麼會有“防自證閉環”這種說法？
因為“自己估算、自己裁剪、自己判定合格”沒有外部證據，出錯時永遠自洽。GSA 強制留一個外部錨點：API 返回的 `usage`。`sent` 只是傳送前估算；`api_prompt_tokens` 只在 `usage_source=api_usage` 時填；`cached_tokens` 只認 API 欄位，缺就 `MISSING`；標定只吃真實比率。這樣報告裡的數字能被第三方複查，不是“自己給自己發合格證”。

### 10.5 更老的原圖被刪，與“原圖不丟”的初衷衝突，怎麼改？
可選項與取捨：
- **A. 永久不刪**：最符合“原圖不丟”，但 2000 張真實截圖就是幾 GB，和“本地輕量、狀態可搬移”衝突；磁碟無上界。
- **B. 現預設 `delete`**：超 96 張刪最舊原圖、保留表行（摘要/編號/標籤還在），回看只能按表轉述；有界但丟細節。
- **C. 歸檔 `archive`（v1.8 已實現，`--album-purge-mode archive`）**：超 96 張不刪，只是從熱快取 `images/blobs/` 移到 `images/archive/`；表行仍標 `purged`（表示不在活躍快取），`image_probe` 可從歸檔讀回原圖；`export` 一併打包；`verify` 查歸檔檔案在盤。磁碟仍會隨原圖總數增長，之後可按配額/壓縮歸檔（如打包 zip/zstd）再治理。
- **D. 分層存**：縮圖 + 原圖歸檔；或把摘要寫得更細，延後必須看原圖的場景。成本是摘要更長，要佔上下文預算。
- **E. 配額 + 提示**：設每 run 原圖配額，滿了不靜默刪，而是提示匯出或選擇清理；使用者體驗最好，但要多一套 UI/互動。

建議：預設保持 `delete`（小體量/演示省盤），需要“原圖永不丟”時開 `archive`；下一版把 `archive` 設為推薦預設並加配額提示。核心原則是：**不要靜默刪，要把“刪/移/歸檔”變成顯式策略並有賬可查**。

### 10.6 表格裡能存原圖嗎？
不能直接存畫素。`album/<cat>.tsv` 是文字賬本，一行約 230 位元組；如果塞 base64 原圖，等於把相簿又搬回 TSV：檔案幾百 MB、檢索/壓實時要讀整張圖、匯出包巨大，而且模型在文字裡也“看不見” base64 影像。正確做法是表格只存 `sha256` 和 `blob` 指標（現已如此），畫素放 `images/blobs/` 或 `images/archive/`；需要看細節時 `image_probe` 去讀檔案。想“表格裡能找回原圖”的真實需求，用 §10.5 的 `archive` 模式（指標還在 + 歸檔檔案在盤）解決。

### 10.7 可以只讀工具呼叫裡的結果、不讀時間上下文和思考鏈嗎？
當前 harness 的訊息只有 `role/text`，沒有時間戳也沒有思考鏈欄位，所以現在沒有東西可跳。設計上：A 段絕不放時間；B 只放對使用者/任務可見的訊息；`R_t` 計劃只放工具名 + 工具結果；思考鏈預設只歸檔進冷日誌（完整度優先），不隨每輪重發。若宿主只給“帶時間戳的歷史”，適配器在寫入 B 之前剝掉時間戳，原始版留在本地日誌。**完整度優先**：剝掉的只應是“重發也無用的後設資料”，不是事實內容。

### 10.8 多 SA / 向量庫 / WAL / CAS / DAG 到底是什麼，為什麼現在不做？
見 §5「遠景：那些被畫出來的餅」——逐項有白話解釋。結論：這些不是被否定，而是**目前不作研究方向**；先把 real50 的真實 usage、單會話外殼與黃金集跑出來，再決定哪塊值得投入。

### 10.9 tiktoken 是什麼？為什麼預設不用它？
是 OpenAI 開源的分詞器庫，用 BPE 把文字切成 token 並按詞表編號，`cl100k_base` 是常見編碼。GSA 的 `est()` 預設用 `char` fallback（1 字元 ≈ 0.6 token 只是兜底常數，不是通用換算；不同模型分詞器不同，Claude 與 GPT 也不一樣），它只是傳送前護欄；真實模式必須靠 API 返回的 `usage` 標定 `calib`。**real50 前 10 輪 `calib` 仍為 1.0，存在低估風險**，要逐輪盯 `deviation_pct` 與 `cap_exceeded_by_real_usage`。`--tokenizer tiktoken` 可用 `cl100k_base` 精確數，但也只作本地估算參考，真實計費仍看 API `usage`。沒裝 `tiktoken` 時 `auto` 自動退回 `char`，不阻塞執行。

### 10.10 為什麼叫 General？
見 §2：按 6 個維度說明通用外殼，不靠「什麼都能幹」的字面意思。

### 10.11 頁面還需要橫向滾動嗎？
不需要：已從三列寬表改成 6 個豎向卡片塊；全文的寬表也一併改成豎向塊/列表，只有 2 列短表保留表格。三張示例圖也改成逐張放大展示（見圖片節），頁面自動縮放。

### 10.12 provider 預設為什麼從廠商專用改成通用協議？
v1.2.1 的原預設只照顧小米 MiMo 一家（`max_completion_tokens` / `thinking` 特例）。v1.8 改為在 `mock` 之外提供兩個通用協議預設：`openai`（Chat Completions，任何相容端點用 `OPENAI_BASE_URL` 接入）與 `anthropic`（Messages API，`ANTHROPIC_BASE_URL`/`ANTHROPIC_API_KEY`/`ANTHROPIC_MODEL`），覆蓋大多數平臺；廠商欄位差異用 `GSA_MAX_TOKENS_FIELD` / `GSA_DISABLE_THINKING` 兩個環境變數兜底，不再為每家寫死預設。cached 欄位對映保留 5 種候選名。

### 10.13 既然模型能看圖，為什麼還要單獨做摘要？
摘要就是模型寫的：真實模式在收圖時呼叫視覺模型生成（`summary_source="vision"`）；mock 模式才用 fixture `caption` 代替。之所以仍要“摘要”這一步，是因為原圖不能每輪重發——把“看過一眼的結論”存成文字，才能保證每次請求 0 位元組原圖；模型要看細節時 `image_probe` 再讀原圖。不是程式另寫一份假摘要，也不是讓模型重複勞動。

### 10.14 工具尾 R 和“時間上下文”衝突嗎？
不衝突：`R_t` 放當前 run 的工具呼叫/結果，在當前 run 結束後歸檔；它不進 A、不在下一輪重發（或在摺疊時壓進狀態卡）。時間戳只寫事件日誌，不寫 A/B，所以不會每輪擊穿字首快取；具體設計已在 §3.1 寫明，程式碼尚未實現（Known Bug 4）。

---

## License

MIT — 見 [LICENSE](LICENSE)。

**值得一提的是：GSA 的金錢成本「巨大」**——本文檔與程式碼的撰寫、除錯消耗來自 WorkBuddy 新使用者贈送的兩千積分、千問 App 免費使用者的月度額度、DeepSeek App 連續一個月的每日免費額度，合計實際支出 **0 元**。若按 MiMo Lite 訂閱套餐 33 元用出 7 億 token 折算，約 4.8 元/億 token（約 0.7 美元/億 token）；agent 寫程式預計消耗 4000 萬 token，千次 API 請求預計消耗 1 億 token，合計約 1.4 億 token，折合約 6.7 元（約 0.9 美元）。

## 寫在最後

至此，README 完結。如果你在它還沒成型時就看到了這裡，歡迎留下寶貴意見。我是高中生，這是我花一個月搭起來的框架；接下來一個月，我會在保證資料真實的前提下驗證它是否正確。感謝你讀到這裡。
