# V1_CONTRACT — general-super-agent 工程契約

> 本文是 V1 實現與驗收的唯一工程口徑。與 README 衝突時，以實現前最新修訂的契約為準。
> 所有閾值均可配置；文中數值為預設/示例值，不是已驗證結論。
> **版本邊界（2026-12-29）**：本契約正文覆蓋 v1.0–v1.2（不含圖片/相簿線）。v1.3–v1.8 的圖片摘要/圖片集/相簿/分類分割槽/歸檔、provider 預設（`openai/anthropic`）與出口預算口徑以 `docs/THOUSAND_TURN_PROTOCOL.md` 附錄 A（A.13–A.16）與 `README.md` 圖片節為準，本文未同步改寫。

---

## 1. 定位、威脅模型與許可權邊界

- 定位：本地/客戶端的會話外殼與出口治理層，服務單一持續會話。
- 執行邊界：優先純使用者態；不依賴 Root/Shizuku/無障礙/系統代理/支付賬戶。
- V1 威脅模型：
  - 防自家程式碼 bug、誤配置、異常回退；
  - 不防惡意外掛/子程序繞過、不防對抗級攻擊；
  - 真正硬閘道器/網路許可權層留後續，不誇大。
- 資料紀律：
  - 不手改日誌、不混模型口徑、不滑窗挑樣本；
  - 所有效能/成本/命中率結論必須附真實 API `usage` 與復現指令碼；
  - 缺失標 `MISSING`，禁止模型補數。

### 1.1 Non-goals（V1 明確不做）

- 不把"防惡意繞過"算進威脅模型（見上文 V1 威脅模型）；
- 不做多 SA DAG、WAL/CAS 框架、Capability 沙箱、審批鏈、重型向量庫。

相鄰實現快照與共存邊界見 [RELATED_WORK.md](RELATED_WORK.zh-TW.md)。

---

## 2. 請求佈局與快取時序

### 2.1 出站順序
```text
[A Canonical Stable Prefix]
  System Prompt + Canonical Tool Schema + prefix_manifest_hash

[B Committed Append-only History]
  只含已完成 run 的合法訊息序列

[D_N Current User Input]

[C_N Turn Context / State Card / Retrieved Tail]
  turn-ephemeral，易變，放尾部

[R_t Active Run Tool Tail]
  assistant(tool_call) ↔ tool(tool_result)
  run-ephemeral，目前 run 內保留
```

### 2.2 不變數

- A 段位元組凍結：工具按 name 排序；canonical JSON（鍵排序、無多餘空白、UTF-8 NFC、固定數字/換行）；禁止寫入時間戳、輪數、心情、版本號等動態內容。
- prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version)。
- System Prompt/模型/介面卡變化 → 新字首鍵，不混用舊快取。
- C_N 必須放 D_N 之後：下一輪刪除 C_N 時，A+B+D_N 仍連續可快取。
- R_t 工具呼叫與結果必須成對、只追加、保持時序，不能插回 D_N 之前。
- 客戶端看不到供應商隱藏字首；rawPromptTokens 僅統計客戶端可見部分。
- 快取有效邊界只誠實宣告到 D_N（及 A/B 已追加部分），不吹全序列命中。

### 2.3 生命週期與歸檔

- turn-ephemeral (C_N)：僅當輪生成有效，不寫回 B；同 run 內凍結，不隨工具步重新整理。
- run-ephemeral (R_t)：多步工具迴圈內保留，避免失憶；run 結束或 compact 後壓縮歸檔。
- 輪結束：
  - 不壓縮：D_N + R_t 原樣 append-only 進 B；
  - 壓縮/Compact：允許一次明確字首重建，結果壓成狀態卡/摘要進 B，重建成本單獨記賬。
- 壓縮觸發統一規則：
  ```text
  should_compact =
    [(window_usage >= soft_threshold_pct)
     OR (remaining_budget < reserved_output + reserved_tool_estimate)]
    AND [(H - L) * cache_discount * R_remaining > H * rebuild_coeff]
  ```
  - 前半是"視窗滿不滿"；後半是**經濟學門禁**，按 λ 判據：`H` 觸發時佔用、`L` 壓後佔用、`cache_discount` 快取輸入價/輸入價（預設 0.1）、`R_remaining` 預計到下次重建的輪數（用最近 50 輪均值估）、`rebuild_coeff` 1.2–1.5。
  - 不滿足經濟學門禁時不壓，哪怕視窗已過閾值；回本條件近似 `10H/(H−L)` 輪。
  - 取消"每 30 輪定時自動壓字首"。

- 壓縮的原子單位與執行者：
  - **落刀位置**：最小單位是「完整 tool-use 對 / 一個階段」，禁止把一次工具迴圈切成半截；單條超大工具輸出用「頭尾存根 + 指標」單獨處理（不參與摘要）。
  - **執行者**：預設確定性抽取優先、便宜模型只潤色；主模型自壓是可選模式，不是預設。
  - **提交**：摘要 + 歸檔範圍宣告 + 指標 + 雜湊作為**一個事件**提交，Guard 透過後才寫入 `B`；重建成本單獨記賬。

### 2.4 與宿主壓縮器的邊界（共存 / 互斥）

- 出口裁剪隻影響本次傳送檢視（`C_N` / `R_t` 等 turn/run-ephemeral 內容），不改寫 `B` 段已提交歷史。
- 壓縮器可插拔：宿主預設、外部實現或 GSA 自帶壓縮均可替換；並存時 GSA 負責會話外殼 / 預算 / 雙欄位審計 / 狀態匯出恢復。
- 互斥事實：部分壓縮實現為獨佔式，另有實現在檢測到其它壓縮實現執行時會自動讓位。若 GSA 在出口改 payload 被識別為壓縮代理而觸發讓位，則按"模式二選一"處理，不宣稱相容。
- 未在目標宿主實測共存前，README 與 release note 不得寫"相容 X"。

## 3. 單會話連續性、模型繫結與遷移

- 對外保持單一 conversation_id，不強制新開窗。
- 內部允許檢查點、壓縮、冷熱切換，使用者感知不斷代。
- 會話繫結單一主模型：禁止兩個模型同時讀寫同一主上下文。
- 換模型/換端必須顯式交接：
  - 凍結舊狀態；
  - 生成模型無關的狀態卡 + 冷日誌指標；
  - 新 run 繫結新模型；
  - 跨裝置只能離線匯出/匯入，預設不靜默同步。
- 上下文邊界：一份上下文 = 一個裝置 + 一個客戶端 + 一個會話 + 一個當前主模型。

## 4. 記憶分層、索引與安全

### 4.1 L1 熱上下文

- 穩定字首 + 最近視窗 + 狀態卡 + 當前輸入 + 當前 run 工具軌跡。
- 視窗按 token/位元組預算優先（參考最近 10~20 輪，硬上限 50 輪可配置）。
- 單次工具輸出硬截斷（示例 2k~4k tokens）；大輸出只留截斷 + 指標 + hash。

### 4.2 L2 摘要/狀態卡

- 後臺非同步、便宜模型生成，預設關思考。
- 必保留：輪次/時間範圍、已確認事實、未決問題/阻塞、關鍵變數/路徑/命令/返回碼/ID/報錯串、冷日誌指標、歸檔範圍宣告。
- 單份預算示例 3k~8k，硬上限 10k；超預算刪除優先順序：
  未決阻塞 > 關鍵路徑與 ID > 最近變更 > 過程敘述。
- 逐條證據錨定：fact_id + evidence_pointer + evidence_hash + version/time + confidence。
- 模型只潤色，不得改關鍵數值/路徑/ID；無法在原始日誌錨定的事實拒絕入索引。
- 摘要自檢門禁：生成時輸出路徑/命令/ID 清單，缺項拒絕寫入；每 10 次抽 1 次雙模型 diff，異常入日誌。

### 4.3 L3 冷日誌與 GC

- append-only 原始歸檔，預設不注入，按 raw_pointer 回查。
- 可審計分層歸檔：熱分片完整，冷分片可壓縮/合併但保留 manifest/hash/事實錨點。
- GC 按引用計數/TTL/分片輪轉；指標失效返回 POINTER_EXPIRED，降級事實錨點。
- 索引：分片儲存、只載入最近 N 條、原子寫（臨時檔案 + rename）、禁止未驗證髒資料入索引。

### 4.4 路徑與 TOCTOU

- raw_pointer/artifact_pointer 白名單限制在 memory/ 下，realpath/resolve 校驗防 ../ 與 symlink 穿越。
- 防 TOCTOU：開啟檔案控制代碼後校驗 hash/快照讀。
- 外部網頁/工具內容標 untrusted；V1 儘量只做 schema 白名單結構化抽取，原文不進主控；不吹標籤即隔離。

---

## 5. 檢索防滾雪球與防自信幻覺

- 檢索結果預設 ephemeral，不寫回 B，下一輪丟棄。
- 固化條件：模型輸出明確引用摘要實體（路徑/ID/數字/報錯串/[ref: sum_x]），且本輪檢索/冷日誌唯一命中、來源 hash 校驗透過，才把指標固化進狀態卡。
- 未引用或校驗不過：拒絕固化，寧可下輪重查。
- 狀態卡必須攜帶已歸檔範圍宣告（哪些輪次/檔案已歸檔、需先調 time_context、不得憑記憶編造）。
- 防幻覺測試：詢問歸檔事實時，看是否先調工具而非硬編。

## 6. 冷啟動離線蒸餾（交接）

- 流程：
  1. 確定性指令碼抽硬事實（正則/JSON/返回碼/路徑存在性/時間戳/tool_call_id/檔案變更/報錯串）；
  2. 便宜模型關思考分塊 map-reduce 潤色敘事；
  3. 生成狀態卡 + 索引；
  4. 失敗/超時/無法錨定 → 降級“硬事實清單 + raw_pointer”，不瞎編。
- 單次硬上限：最大讀取位元組/塊數/輸出 token/超時。
- 增量蒸餾：只處理上次 checkpoint 後新增日誌；舊日誌歸檔不動。
- run-ephemeral 工具結果進 L2：只抽狀態變化/關鍵返回碼/路徑/ID/冷指標；原始大輸出不喂潤色模型。
- 優先順序：冷日誌離線蒸餾 > 舊快取熱時尾部追加觸發；最壞接受一次重建，絕不反覆。

---

## 7. 子代理協議與熔斷

- 只回：status + result_summary(≤2000 tokens) + raw_log_pointer。
- 失敗附：error_code + last_error_summary(≤300 tokens) + evidence_pointer。
- max_tokens_per_task 分級：light=4000 / standard=20000 / heavy=全域性預算審批硬頂，與 result_summary≤2000 分開。
- artifact 二次拉取：expand_artifact(pointer, section, limit)，max_expand_calls=2，單次限額 2000，計入總預算。
- 熔斷：max_steps、timeout、總 token 上限；失敗只回狀態與指標。
- 取消傳播：主控超時/中斷級聯 cancel token，停後續步驟與重試；承認已發出的單次 LLM 請求無法撤回，不吹取消即停計費。
- 禁止原始刷屏日誌回灌主上下文。
## 8. 雙欄位探針、預算與賬本

- 探針位置：adapter/出口組裝最終 payload 處。
- 裁剪前 rawPromptTokens（含工具 schema/隱藏字首估算）；裁剪後 sentPromptTokens。
- 按 request 記錄、按 turn 彙總；重試/流式中斷單列。
- 對賬主口徑：真實 API usage；本地 tokenizer 偏差只作異常提示，不設死 5% 誤報。
- 顯式對映 cached 欄位（OpenAI cached_tokens、Anthropic cache read/creation 等）；無欄位只報裁剪量，不冒充命中率。
- 傳送前預算預留：輸入 + 最大輸出 + 工具預估 + 子代理預算，先扣賬本再發。
- 探針日誌脫敏，不記金鑰/PII，設保留期。

---

## 9. 驗收、黃金集與基線

- 黃金集 30~50 條長會話任務，標註關鍵實體/路徑/決策/未決項；定位迴歸守門，不作統計顯著性結論。
- 固定條件：模型版本、溫度、工具 mock/網路延遲、快取冷熱、A/B 交叉順序。
- 確定性硬門禁：
  - sentPromptTokens 超 cap 透過率 100%；
  - 歸檔實體回取率 ≥95%（明確分母與版本覆蓋）；
  - 成本/重複工具呼叫不退化超守門線；
  - 摘要自檢透過率與抽樣 diff 異常率。
- 必看任務指標：任務成功率、答案正確率、人工接管率、誤降級率、重複工具呼叫次數、P50/P95 延遲、每百輪成本。
- 基線：全歷史單會話 / 固定滑動視窗 / 簡單滾動摘要 / 無狀態卡純 RAG / 本方案。
- 公開 benchmark 僅參考；私有長會話以自建復現實驗為主。
- 成本明細含主鏈、子代理、後臺摘要、冷蒸餾、重試；壓縮重建單獨記賬。

## 10. Fail-Closed、恢復與單寫佇列

- 傳送前 Guard：
  sentPromptTokens <= hardCap、字首 manifest 匹配、狀態卡/歸檔宣告版本合法、工具輸出已截斷、crop_active=true、預算預留透過。
  任一失敗本地攔截。
- 異常降級：停本輪、保留冷日誌、用狀態卡/冷蒸餾開小上下文或只讀降級；絕不靜默回退完整歷史。
  實現階梯（見 THOUSAND_TURN_PROTOCOL 附錄 A.4）：`trim_card → escalate_cap（单列记账）→ stop`；字首 hash 變化不降級、直接 fail-closed。
- 重啟自檢：manifest/CRC/SHA256 校驗；壞 JSONL/半寫摘要/孤兒 temp 隔離到 quarantine/；後臺重建索引 + 只讀兜底。
- 只讀安全模式恢復出口：rebuild index / export state / start new run。
- 單寫佇列：
  - P0 前臺（使用者輸入/工具迴圈/狀態卡臨界寫/Guard）不可被後臺阻塞；
  - P1 後臺（摘要/冷蒸餾/索引重建）低優、可中斷、可降級；
  - 佇列滿丟/延後 P1，絕不阻塞 P0。
- 崩潰原子性：每檔案臨時檔案 + fsync + rename；大檔案分段 + manifest 版本；啟動恢復掃描 + 冪等鍵。
- cp.active 由啟動自檢 + 每請求 Guard 維護；未 true 禁止自動任務，只允許手動小會話/只讀降級。

## 11. 目錄結構（規劃）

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

- runtime/、真實 .env、原始日誌、大 artifact 不進 Git，必須備份。

---

## 12. V1 實施順序與明確不做

### Phase 0（先做，且是唯一必須先做完的）

1. 獨立目錄 + 備份/匯出/校驗指令碼（最小恢復演練：匯出 → 清空 → 恢復 → 校驗透過）；
2. 出口裁剪 + raw/sent 雙欄位 + 傳送前 Guard + 預算預留；
3. 手動狀態卡（含冷日誌指標）+ `/compact` 觸發，壓縮器可插拔介面先留樁；
4. 5 條真實任務對照，落真實 API usage，輸出第一張 `raw` vs `sent` 與 `usage` 對賬表；
5. 發版門禁：只要求「修完阻斷最小閉環的 P0 + 跑出真實 usage」，不要求修完所有已知 bug；透過即發 `v0.1-alpha`。

### Phase 0 的驗證口徑

- 按 [THOUSAND_TURN_PROTOCOL.md](THOUSAND_TURN_PROTOCOL.zh-TW.md) 預註冊：10 輪冒煙 → 50 → 200 → 1000；mock 只驗管道，真實結論只認真實 API `usage`。
- 出口引數（soft/low 水位、經濟學門禁、狀態卡硬預算、`--margin` 與 `calib.max_ratio` 標定、真實 usage 對賬、冷日誌回查注入）以協議 **附錄 A（v1.1 / A.6 / A.8）** 為準；最小 harness 與單測見 [experiments/](../experiments/)。
- v1.2 起：狀態卡入卡必須帶 `fact_id/evidence_hash` 錨點（拒入無證據行）、單寫鎖 + 崩潰恢復、`--tokenizer tiktoken`、冷日誌專屬 probe（與不裁的金絲雀分開記）。

### Phase 1–2

- 冷日誌抽硬事實、摘要證據錨定、索引/恢復、子代理限長與熔斷。

### Phase 3+

- 多介面卡、黃金集迴歸、多 SA 編排（僅在前置驗證透過後）。

### V1 明確不做

- **壓縮演算法實現 / 自建 compaction 引擎 / 替換宿主壓縮器**（這是 adjacent projects 的職責，見 RELATED_WORK.md）；
- 多 SA DAG、WAL/CAS、Capability 沙箱、審批鏈、重型向量庫；
- 自動支付/驗證碼/自動下單；
- 未實測的數字宣稱。
