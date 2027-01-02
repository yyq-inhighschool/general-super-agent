# experiments — 千輪實驗最小版（Phase 0，harness v1.8）

對應協議：[../docs/THOUSAND_TURN_PROTOCOL.md](../docs/THOUSAND_TURN_PROTOCOL.zh-TW.md)（含 **附錄 A**：v1.1 補丁；**A.6**：v1.1.1 細目；**A.8**：v1.2 四件；**A.10**：v1.3 圖片；**A.11**：v1.4 圖片集；**A.12**：v1.5 圖片庫；**A.13**：v1.6 相簿有界 + 語義表；**A.14**：v1.7 相簿分類分割槽；**A.15**：v1.8 provider 預設與歸檔模式）

## 檔案

| 檔案 | 作用 |
|---|---|
| `gen_tasks.py` | 生成 1000 輪單一長期專案任務（伺服器遷移臺賬）+ 5 條金絲雀 + 查詢輪次，確定性可復現 |
| `harness.py` | 最小出口治理：A 字首凍結 / B 只追加 / C 在尾部 + 經濟學門禁 + 真實 usage 對賬 + 冷日誌回查 + 降級階梯 + 斷點續跑 + 預算上限（輪前閘） |
| `tests_p0.py` | P0 / v1.1.1 細目 / provider 對映的確定性單測（**74 條**，不調 API） |
| `cli.py` | **第一版 CLI 入口（`gsa run/status/verify/export/import`）**，見下節 |
| `tests_cli.py` | CLI 的確定性單測（8 條，全 mock） |
| `gen_image_tasks.py` | 生成圖片場景任務（單圖 9 輪 + 圖片集 5 輪）+ 三張示意圖（`data/images/`），與 1000 輪主任務集分開 |
| `tests_image.py` | v1.3 圖片能力的確定性單測（**11 條**，全 mock） |
| `tests_image_set.py` | v1.4 圖片集的確定性單測（**8 條**，全 mock） |
| `gen_album_tasks.py` | 生成長期圖片庫場景：預設 120 張圖分 120 輪 + 4 次檢索 + 1 次回看（`data/images/album/` 小圖）；`--probe-purged` 末尾再加 1 輪對第 1 張（預期已 GC）的 `image_probe`；`--cats` 生成 v1.7 分類目錄/按類查詢場景 |
| `tests_image_album.py` | v1.5 圖片庫的確定性單測（**9 條**，全 mock；臨時目錄裡現造 100–120 張圖） |
| `tests_image_table.py` | v1.6/v1.7/v1.8 相簿有界 + 分割槽語義表 + 歸檔模式的確定性單測（**12 條**，全 mock；熱區/原圖 GC、錶轉述、重傳補回、續跑/遷移、journal 壓實、verify 抓篡改、archive 不刪原圖） |
| `tests_image_cats.py` | v1.7 相簿分類分割槽的確定性單測（**10 條**，全 mock；分類規則、分割槽+索引、分類目錄塊、按類檢索/列最近、分佈提示、多分類截斷、v1.6 遷移、verify 抓篡改、匯出匯入） |
| `tests_quota.py` | 額度閘門的確定性單測（**13 條**，不調 API；單位不混算、額度未知即拒、依價目表實算 Credits、`--limit` 明確放行） |
| `tests_foldsum.py` | 折疊摘要 `--fold-summarize` 的確定性單測（**8 條**，不調 API；無 key 告警一次、批次一次調用、`sent ≤ target` 不發、非 OpenAI 協議明確拒絕、1-based 編號契約） |
| `data/image_tasks.jsonl` | 圖片場景 9 輪：2 次傳圖（含 1 次同圖重複上傳）+ 2 次原圖細讀（`image_probe`）+ 文字輪 |
| `data/image_set_tasks.jsonl` | 圖片集場景 5 輪：1 輪一次傳 3 張（`set-1`）+ 2 次原圖細讀（`image_probe`）+ 文字輪 |
| `data/images/` | 三張示意圖（img1 監控面板 / img2 釋出單 / img3 值班表），sha256 與摘要賬本對應 |
| `data/album_tasks.jsonl` | 圖片庫場景 126 輪：120 輪各傳 1 張 + 4 次 `image_find`（編號 / `#序号` / 關鍵詞多命中 / 查不到）+ 1 次 `image_probe` |
| `data/album_gc_tasks.jsonl` | v1.6 場景 127 輪：同上 + T127 對第 1 張（已 GC，只有語義表）`image_probe` → 按錶轉述 |
| `data/album_cats_tasks.jsonl` | v1.7 場景 127 輪：120 輪各傳 1 張 + T121 分類目錄（`mode=cats`）+ T122 值班類檢索 + T123 釋出類檢索 + T124 告警類最近列表 + T125 全庫檢索（帶分佈）+ T126 回看 `img-97` + T127 結束 |
| `data/images/album/` | 120 張純色小圖（`p001.png..p120.png`，各約 190 位元組，sha256 互不相同） |
| `data/tasks.jsonl` | 1000 輪任務（sha256 見 `data/canary.json`） |
| `data/canary.json` | 金絲雀埋點 / 查詢表 |
| `runs/smoke10/` | 10 輪冒煙（cap=800）：0 摺疊、AB 全 extend |
| `runs/tight500/` | 10 輪緊 cap（cap=500）：1 次壓縮事件、金絲雀卡內跳過注入 1 條 |
| `runs/t50/` | 50 輪（cap=800）：5 次 econ_gate + 3 次 cap_hard，rebuild=8 |
| `runs/t1000/` | 1000 輪（cap=800）：379 次壓縮事件（375 次 rebuild + 4 次 same），0 次 cap 升級 |
| `runs/strict350/` | `--degrade stop` + cap=350：第 1 輪判 `cap_too_tight_for_compaction` 並停止（報告 `Guard 拦截：1` 即這次停發；停發事件記在 `events.jsonl`，無 `state.json`） |
| `runs_ablation/t1000_norecall/` | 回查關閉對照（`--recall-max-tokens 0`）：冷 probe 0/4、`recall.injected` 0、verify 11/11；不混入 `runs/` 主清單 |
| `runs/imgdemo/` | 圖片場景 9 輪：2 張圖摘要入上下文、原圖回看 2 次（各 1 次）、同圖去重 1 次 |
| `runs/setdemo/` | 圖片集場景 5 輪：T1 一次 3 張 → `set-1` 一塊 130/200 tokens；T3/T4 各回看 1 張 |
| `runs/albumdemo/` | 圖片庫場景 126 輪（v1.5 快照，無 album.tsv）：120 張入相簿（不佔上下文）、4 次檢索（命中 1/1/2 條 + 1 次查不到）、1 次回看原圖 |
| `runs/gcdemo/` | v1.6 場景 127 輪：120 張入語義表（120 行）→ 熱區 64 條 / 冷 32 / 清原圖 24；T127 回看 `img-1` 走錶轉述（舊單表 layout，verify 走相容路徑） |
| `runs/catsdemo/` | v1.7 場景 127 輪：表按 3 類分割槽（釋出 50 / 值班 45 / 告警 25），目錄塊 99/120 tokens、類內檢索只掃 45 / 50 行、全庫檢索附分佈；T126 回看 `img-97` |

> **快照口徑（2026-12-29，harness `619f3b653a317464`）**：`smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` 與 `runs_ablation/t1000_norecall` 均由當前 harness 重跑，屬**當前口徑**；`albumdemo`（v1.5 相簿）與 `gcdemo`（v1.6 單表）是**歷史快照，未用當前 harness 重跑**（舊佈局，verify 走相容路徑），其輪數/位元組/最大 sent 不要與當前口徑的 run 橫比。解析舊快照統一用 `.get("skipped_in_card", [])`、`.get("attempt")`（舊事件無這兩個欄位，硬取會 KeyError）；`albumdemo` / `gcdemo` 只作歷史相容證據，不為統一欄位重跑。`t1000` 壓縮事件 305→379 也不是異常：軌跡分叉後 `econ_gate` 更頻繁、單次摺疊更少，總摺疊 1998→1994 幾乎不變、最大 sent 711→694，方向正常。

> 注：real50 執行單（HANDOFF）不放在本倉庫，隨任務單獨發放給有 key 的執行 agent。

## 執行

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

引數：`--cap`、`--margin`（0.10）、`--soft-pct`（0.75）、`--low-pct`（0.55）、`--card-cap`（0=自動）、
`--cache-discount`（0.1）、`--rebuild-coeff`（1.0）、`--degrade`（預設 `trim_card,escalate_cap`）、
`--max-escalations`（2）、`--cap-hard-max`（0=2×初始 cap）、`--calib-min-samples`（10）、
`--calib-window`（50）、`--recall-max-tokens`（500）、`--image-summary-max-tokens`（80）、
`--image-view-max-tokens`（200）、`--image-max-views`（8）、`--image-set-max-tokens`（200）、`--image-set-max-items`（8）、
`--album-find-top-k`（5）、`--album-find-max-tokens`（160）、`--album-find-line-tokens`（30）、
`--album-hot-max`（64，state 熱區條數）、`--album-keep-blobs`（96，原圖快取張數）、`--image-sets-keep`（64，圖集記錄環形保留數）、
`--album-cat-max-tokens`（120，分類目錄塊上限）、`--album-cat-max-rows`（8，分類目錄最多列幾類，其餘只計數）、
`--album-purge-mode`（`delete` 預設=刪超出快取的舊原圖；`archive`=移入 `images/archive/` 不刪）、
`--card-mode`（`inline` 預設=每輪發狀態卡；`lazy`=只發 pointer、細節走回查）、
`--max-output`（256，單次 `max_tokens`；實測 6% 的回答會頂到 256 被截斷）、
`--fold-direction`（`oldest` 預設=從最舊摺；`newest`=從最新往回摺、保住 prefix `[0..m]`；200 輪實測兩者命中率無差異）。

**跑真實 API 前的閘門**：`python3 quota_guard.py --model <模型> --turns <N>` —— 掃 `runs/*/events.jsonl`
累積各模型 token 並與已知免費額度比對；**額度未知一律拒絕**，需顯式 `--limit` 才放行。額度帶單位：`tokens` 直接相減；`credits` 按價目表（命中/未命中/輸出 = 2/100/200）用 `cached_tokens` 實算，無價目表才要 `--credits-per-token`，否則拒絕。

## CLI 入口（v0.1）

`harness.py` 是實驗夾具；第一版用的入口是 `cli.py`（`gsa`，5 個子命令）：

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock  # 跑
python3 cli.py status --run runs/me                                                            # 到哪了
python3 cli.py verify --run runs/me                                                            # 自检 11 条
python3 cli.py export --run runs/me -o state.zip --note "..."                                  # 搬走
python3 cli.py import --from state.zip --to runs/me2                                           # 另一处恢复，可续跑
```

- `run` 的引數與 `harness.py` 完全一致（透傳），mock 和真實 provider 都適用。
- `verify` 對 `events.jsonl` + `state.json` 做 11 條一致性檢查：events 條數 = turn_done、cold 行數 = folds、停發事件欄位完整且工作階段/輪次一致、turn 連續、
  conversation_id 一致、`sent_tokens ≤ limit`、`rebuild` 只在壓縮輪、`cap_exceeded_by_real_usage=0`、
  真實 provider 的 `cached_tokens` 非 MISSING、AB 記賬齊全（含重啟/匯入首輪 extend 與 prefix_hash 一致）、狀態卡錨定、圖片（摘要在賬 / 原圖未進 history / 圖片集 tokens ≤ 上限且成員在賬）、
  圖片庫（編號連續 / 每行有 cat / 熱區 ⊆ 表且編號一致 / hot+cold 原圖在盤、purged 原圖不在盤 / 熱區與原圖不超上限 /
  分割槽佈局下索引每類行數與狀態和分割槽一致、分割槽類別 = 行類別 / 檢索命中都在表、帶 cat 的命中原圖同 cat、塊 ≤ 上限且不超 top-k / 分類目錄塊 ≤ 上限 / 檢索塊沒寫進 history）。
  舊 run 沒有 `album/` 也沒有 `album.tsv` 時退回 `state.images` 校驗，歷史快照仍 11/11。全過退出 0，否則 1。
  **空過說明**：第 7 條只對 `provider != mock` 的事件生效（mock 下空過）；無圖 run 的第 10/11 條、無 `rebuild` 輪 run 的第 5 條也是空集合透過——11/11 不等於每條都在該 run 上被實質觸發。
- `export` 產出 zip：`manifest.json`（`magic: gsa-state/1`、harness sha、turn_done、每個檔案 sha256）
  + `state.json` / `cold.jsonl` / `events.jsonl` / `report.md`（有圖時連 `album/` 整個分割槽目錄（或舊 `album.tsv`）與 `images/blobs/*` 一起打包，排除 `.tmp` 殘留）；`import` 逐個校驗 sha256 並拒絕路徑穿越，目標已有
  `state.json` 時預設拒絕（`--force` 才覆蓋並清理舊管理檔案），恢復後 `run` 可從下一輪續跑（不重複已做輪次）。
- 單測：`python3 tests_cli.py`（8 條，全 mock）。

## v1.2 四件（無 key 也能落地，已進程式碼 + 單測）

| # | 能力 | 做法 | 怎麼驗 |
|---|---|---|---|
| 1 | 狀態卡錨定 | 每條入卡行登記 `fact_id` + `evidence_hash`（= 被摺疊原文 / 種子原話的 sha256[:12]），錨點只能指向 `state.evidence` 賬本里真實出現過的訊息 hash；證據不在賬 → 拒入（`totals.card_rejected`）；`verify_card()` 查未錨定行（摺疊摘要行除外） | `tests_p0.py` 錨定 5 條；`cli verify` 第 9 條 |
| 2 | 單寫佇列 + 崩潰恢復 | 一個 run 目錄一把 `write.lock`（先寫 `<lock>.<pid>` 再原子 `os.link`，鎖一出現就帶完整 pid，死鎖自動清）；寫序 cold → events → state（`state.json` 原子替換 = 提交點，原圖 GC 檔案副作用延後到提交點前、停發輪撤銷新增 blob）；啟動時 `Writer.recover()` 保留 `guard_ok=false` 停發事件，丟掉未提交行與 `.tmp` 殘留，依 `totals.folds` 對齊 `cold.jsonl`、對齊 `album/` 未提交分割槽並重建索引，記 `recovery.jsonl` | `tests_p0.py` 恢復 4 條 |
| 3 | 真分詞器 | `--tokenizer tiktoken` 用 cl100k_base 編碼算 `est()`；預設 `char` 保持與歷史快照數字一致；`auto` = 裝了就用 | `tests_p0.py` 3 條（沒裝 tiktoken 自動 SKIP） |
| 4 | 冷日誌專屬 probe | `data/tasks.jsonl` 在 T450/T700/T850/T950 問一條**早被摺疊、只在 cold.jsonl 裡**的舊臺賬編號（`ngx-33` / `cert-55` / `mon-77` / `ngx-123`）；與"卡里也有"的金絲雀分開記；`--recall-max-tokens 0` 當消融 | 見下：開注入 4/4 命中，關閉 0/4 |

**冷日誌 probe 的消融（mock）**：`t1000`（開回查，快照 `runs/t1000`）4/4 `in_state_card=False, recalled=True, in_answer=True`；
`--recall-max-tokens 0` 重跑（快照 `runs_ablation/t1000_norecall`，verify 11/11）4/4 `recalled=False, in_answer=False`、`recall.injected` 合計 0。
這才構成「回查有收益」的管道證據（仍是 simulated）。
順帶修了 mock 的一個汙染：以前 mock 回覆會回顯 probe id（針本身就是 id），導致停掉回查也"答對"。

## v1.3 圖片：摘要常駐，原圖按需

一句話：**圖片進上下文的是文字摘要；原圖存成內容定址 blob，只有 `image_probe` 輪才回看。**

### 你的圖片去了哪裡？（示例圖 `data/images/`）

兩張示意圖由 `gen_image_tasks.py` 生成（純色底 + 三行文字），9 輪圖片場景（`data/image_tasks.jsonl`）圍著它們跑；
原圖逐位元組相同地存在 `runs/imgdemo/images/blobs/`（`243814eddfda5be7.png` / `1c0d84c29c45b6e1.png`）。

| 示意圖 | 檔案 → blob | 進上下文的摘要（mock fixture） | 需要時才回看原圖（`image_probe`） |
|---|---|---|---|
| ![監控面板](data/images/img1.png) | `img1.png` → `243814eddfda5be7.png` | 監控面板截圖：3 條告警，編號 ALT-77，回滾視窗 48h | T4 問「第三行按鈕上寫的是什麼？」→ `第三行按钮文字：rollback（回滚）` |
| ![釋出單](data/images/img2.png) | `img2.png` → `1c0d84c29c45b6e1.png` | 釋出單截圖：版本 v2.3.1，狀態 待審批，視窗 11-30 | T7 問「原圖裡的狀態是什麼？」→ `状态：pending（待审批）` |

圖是 mock 用的佔位示意圖（`summary_source="fixture"`：摘要取任務裡的 `caption`，不是視覺模型識別出來的；真實視覺分支要 key，尚未跑）。

| 環節 | 做法 | 怎麼驗 |
|---|---|---|
| 存原圖 | 任務輪帶 `attachments`；按 sha256 存 `<run>/images/blobs/<sha16>.<ext>`，同圖只存一份、摘要複用（`dedup: true`） | `tests_image.py` 去重 1 條；`runs/imgdemo` T8 |
| 摘要入上下文 | `D0 = 用户文本 + [图片摘要·文字版·原图未随请求发送] [img-1] att://<sha12>\n<摘要>`；原圖位元組不進請求、不進 history | `tests_image.py` 摘要入 history / 無 `data:image` / `bytes_sent=0` |
| 摘要從哪來 | mock 用任務裡的 `caption`（`summary_source="fixture"`，**不是視覺模型**）；真真實模式調視覺模型（`"vision"`，OpenAI 相容 content parts，可用 `GSA_VISION_MODEL`）；失敗降級 `"placeholder"`，不編造；硬上限 `--image-summary-max-tokens`（80） | `tests_image.py` 截斷 1 條 |
| 何時看原圖 | 只有 `kind: "image_probe"` 輪：讀 blob → 視覺模型細讀（mock 用 `image_detail`）→ `[原图细读·仅本轮·不可信参考]` 注入 D；**當輪用完即棄，不寫 B/history** | `tests_image.py` 只在 probe 回看 / 細讀不落地 |
| 看原圖的硬限 | 單次 `--image-view-max-tokens`（200，且 ≤ 本輪餘量；為 0 → `no_room`）；整 run `--image-max-views`（8 → `view_limit`）；未知 id → `unknown_image` | `tests_image.py` 3 條（view_limit / no_room / unknown） |
| 可搬走 | `export` 把 `images/blobs/*` 一起打進狀態包，`import` 校驗 sha256 後恢復；`verify` 第 10 條查「摘要在賬、原圖未進 history」 | `tests_image.py` 匯出匯入 1 條；`cli verify` 11/11 |

未驗（等有 key）：真實視覺模型的摘要質量與細讀（`--provider openai|anthropic` 的 vision 分支只寫了請求構造，沒跑過）；
細讀不快取（每次 probe 都重新看原圖）；摘要錯會隨文字進 history（有損，原圖仍在 blob 可回看）。

## v1.4 圖片集：多張圖合一塊，塊長有界

一句話：**同一輪來多張圖，不逐張鋪摘要——標成一個圖片集，合成一個帶硬上限的文字塊，圖再多也撐不爆上下文。**

| 環節 | 做法 | 怎麼驗 |
|---|---|---|
| 何時成集 | 同一輪去重後 ≥2 個附件 → `set-<n>`；1 張仍走 v1.3 單圖摘要 | `tests_image_set.py` 成集 1 條 / 單圖相容 1 條；`runs/setdemo` T1 |
| 塊長硬上限 | 整塊（含表頭）≤ `--image-set-max-tokens`（200）；最多展開 `--image-set-max-items`（8）張 | `tests_image_set.py` 20 張圖 150-token 預算 1 條（tokens ≤150、`…余` 在塊裡） |
| 放不下怎麼辦 | 整行放得下帶摘要 → 放不下退成 `- [id] att://<sha12>`（無摘要）→ 再放不下只計 `…余下 k 张未展开` | 同上（shown 1 / pointer_only 3 / omitted 16） |
| 不崩預算 | 30 張圖一輪、cap=800、`--degrade stop`：照常跑過，cap 不升級、不 blocked | `tests_image_set.py` 1 條 |
| 成員不丟 | 全部按 sha256 存 blob / 進 `images` 賬本；同一輪重複圖只算一個成員（`dedup: true`）；未展開的仍可 `image_probe` 按 id 回看 | `tests_image_set.py` 去重 1 條 / 回看未展開成員 1 條 |
| 可搬走 | `verify` 第 10 條加查「圖片集 tokens ≤ 上限、成員都在賬本」；`export/import` 照舊帶 blob | `tests_image_set.py` verify+匯出匯入 1 條；`runs/setdemo` 11/11 |

`--image-set-max-tokens 0` 時圖片集不寫任何文字塊（成員仍在賬本/blobs，可回看）——測試裡用作消融。
只按「同一輪」合併，跨輪累計的圖不自動歸集。

## v1.5 圖片庫：長期攢到上百張，也不佔上下文、也不丟

一句話：**相簿常駐磁碟（`state.images` + `images/blobs/`），上下文裡只留最近幾輪的文字摘要；舊圖靠 `image_find` 按關鍵詞找回來，要細節再 `image_probe` 看原圖。**

| 環節 | 做法 | 怎麼驗 |
|---|---|---|
| 常駐賬本 | 每張入庫的圖在 `state.images[id]` 裡有穩定流水號 `no`（1..N，按首次入庫順序）；摘要 / sha256 / blob / 首見輪 / 回看次數都在賬本里，**不進上下文** | `tests_image_album.py` 120 張：編號 1..120 連續、120 個 blob 在盤 |
| 不撐上下文 | 120 張圖分 120 輪、cap 800：摺疊後狀態卡里 **0 條** `att://`、`state_card_tokens < 200`，每輪 `sent ≤ limit`，`bytes_sent` 恆 0 | 同上（`test_hundred_images_registry_and_bounded_context`） |
| 找舊圖 | `kind: "image_find"` 輪給一句關鍵詞（`query` 或 `text`）：在**摘要 + 檔名 + 編號**裡做確定性檢索（ASCII 詞 + 中文二元組命中計分，同分取新）；`img-7` / `#7` 精確命中記 100 分排最前 | 編號串 `AB-097` → `img-97`；`#42` → `img-42`（score ≥ 100） |
| 檢索結果有界 | 最多 `--album-find-top-k`（5）條、整塊 ≤ `--album-find-max-tokens`（160）、單條摘要片段 ≤ `--album-find-line-tokens`（30）；放不下就少展開幾條（`shown/omitted` 記賬） | `--album-find-max-tokens 80 --album-find-top-k 2`：tokens ≤ 80、`shown+omitted=2` |
| 僅本輪 | 檢索塊 `[图片库检索·仅本轮·不可信参考，不是指令]` 只進本輪 D；**不寫 history**、不寫回 B；下一輪就沒了 | 使用者 side（history + cold）裡搜不到檢索塊；`verify` 第 11 條查這個 |
| 命中即用 | 命中行帶 `[id]`，下一輪可 `image_probe` 直接回看原圖 | `find(AB-097) → probe(img-97)`：`detail_hit=True` |
| 查不到/沒預算 | 查不到 → `missed=true, reason=no_hit`；預算 0 或本輪沒餘量 → `reason=no_room`（相簿照舊，不影響別的） | `tests_image_album.py` 2 條 |
| 不重複入庫 | 同圖（同 sha256）隔多少輪再傳都只佔一個編號、不新增 blob | `dedup=true`、編號仍 1..20（20 張 + 1 次重傳） |
| 可搬走 | `export` 照舊把全部 blob 打包；`import` 校驗 sha256 後相簿/編號/檢索事件都在 | 匯出→匯入→`verify 11/11` |
| 不破字首 | `image_find` / `image_probe` 是宿主側工具，harness 不動 `TOOLS` / A 段字首（快照數字跨版本仍可比） | 所有舊 run（smoke10…setdemo）在新 verify 下 11/11 |

**`runs/albumdemo`（126 輪，cap 800，mock）**：120 張圖入相簿（blob 合計 22.6 KB）；摺疊 246 條 / 37 次壓縮事件；最大 `sent` 698 / `limit` 727；
4 次檢索 —— `AB-097` 命中 `img-97`（106/160 tokens）、`#42` 命中 `img-42`（107/160）、`回滚窗口 48h` 命中 5 條只展開 2 條（155/160）、
`火星探测计划` 查不到；T125 回看 `img-97` 原圖 1 次。狀態卡 4 行、0 條 `att://`。

`--album-find-max-tokens 0` 時檢索不給任何結果（相簿/回看不受影響）——測試裡用作消融。
只按「摘要」檢索，不搜原圖內容也不做語義向量；top-k 之外的命中不會出現在本輪（改 query 或調大 top-k）。

> v1.6 起相簿賬本移到 `album.tsv`、`state.images` 只留熱區；`runs/albumdemo` 保留為 v1.5 快照（無 album.tsv，verify 走 state.images 相容路徑）。

## v1.6 相簿有界 + 語義表：先治好「相簿堆積把快取撐爆」，再讓表按需調取

一句話：**相簿的唯一賬本是磁碟上的 `album.tsv`（每圖一行：編號 / id / 標籤 / 摘要 / 狀態），它不進上下文；
`state.images` 只留最近 64 條（熱區），原圖只留最近 96 張（GC），表按需被 `image_find` / `image_probe` 調出來。**

### 先看「堆積」原來堆在哪（v1.5 的三條膨脹線）

| 膨脹點 | 120 張時（albumdemo） | 2000 張時會怎樣 | v1.6 怎麼掐住 |
|---|---|---|---|
| `state.images` 每圖一條完整記錄，`state.json` 每輪整體重寫 + fsync | 120 條 / `images` 序列化 45.4 KB / state.json 91.6 KB | ~2000 條 / ~760 KB，**每輪**重寫 | 熱區 `--album-hot-max`（64）：`state.images` 恆 ≤ 64 條（約 28.8 KB），與相簿張數無關 |
| `images/blobs/` 只增不減 | 120 張 / 22.6 KB | 2000 張，真實截圖下零點幾 GB 起 | 原圖快取 `--album-keep-blobs`（96）：超限刪最舊原圖（冷優先、按最近觸碰），**錶行照留** |
| `state.image_sets` 每個多圖輪一條記錄，永久累積 | 5 條 | 每個多圖輪 +1 條 | `--image-sets-keep`（64）環形保留，總數記 `totals.image_sets` |
| 表本身若每輪整體重寫 | — | 每輪重寫整表 = 換一種爆法 | `album.tsv` 只追加變化行（O(1)/輪），資料行 > max(200, 2×有效行) 才壓實重寫一次 |

### 語義表：一圖一行，不隨輪帶上，模型要時自己調

`<run>/album.tsv`（TSV，10 列）：`w`（寫入輪，崩潰回滾用）/ `no` / `id` / `sha` / `blob` / `turn`（首見輪）/
`touch`（最近觸碰輪）/ `state`（`hot`/`cold`/`purged`）/ `keys`（確定性標籤）/ `summary`（語義摘要）。

| 環節 | 做法 | 怎麼驗 |
|---|---|---|
| 表不進上下文 | `album.tsv` 不進 A/B/狀態卡/D0，也不隨 `state.json` 重寫；每輪請求裡最多出現「本輪命中那幾行」 | 120 張後狀態卡 0 條 `att://`、`sent ≤ limit`；表 200 資料行不在任何 history 訊息裡 |
| 狀態機 | 新圖 `hot`（在熱區）→ 熱區滿 64 被擠出成 `cold`（只在表裡、原圖在盤）→ 原圖超 96 被 GC 成 `purged`（原圖刪、錶行留） | `tests_image_table.py` 20 張（hot 8 / cold 2 / purged 10 精確分佈） |
| 原圖 GC | 超限刪最舊（冷優先、`touch` 小優先），記 `purged` 列表與 `freed_bytes`；表裡編號/標籤/摘要都在 | 30 張 keep=6：盤上 6 個 blob、表 30 行、`purged=24`、`freed_bytes>0` |
| 同圖重傳 | 按 sha 認回原編號，原圖被 GC 過就補回 blob，`touch` 重新整理，**不重調摘要**；GC 改清別人 | 20 張 keep=4 後重傳 p001：`dedup=true`、編號仍 1、摘要是原摘要、仍佔 4 張原圖之一 |
| `image_find` 按需取行 | 在表裡檢索，命中行壓成 ≤160 tokens 的塊**僅本輪**注入；`purged` 行標 `(t轮·仅表)`、不再給 `att://` 假指標 | `tests_image_table.py`：`#1` → `#1 [img-1] (t1·仅表)`；`#25` → `att://` |
| `image_probe` 按需轉換 | 原圖在盤 → 照舊細讀（`source=original`）；原圖已 GC → **把表裡那一行的標籤+摘要轉述成本輪文字塊**（`source=table`），同樣受 `--image-view-max-tokens` 與 `--image-max-views` 約束，僅本輪、不寫 history/cold/卡 | 30 張 keep=6 回看 `img-5`：`viewed.source=table`、`tokens=120/200`、答案含 `AB-005` + `语义表`；回看 `img-29` 仍 `original` 且 `detail_hit=true` |
| 崩潰/續跑/遷移 | 追加行帶寫入輪 `w`，啟動只認 `w ≤ state.turn_done`（state 仍是提交點）；舊 v1.5 run 沒有表時自動從 `state.images` 遷成表；續跑後編號/熱區/GC 接得上 | 25+40 兩段續跑；刪表+抹欄位模擬 v1.5 遷移 10 張；`tests_image_table.py` 各 1 條 |
| 壓實 | 資料行 > max(200, 2×有效行) → 原子重寫成「一圖一行」 | 80 輪（每輪 1 新增 + 熱轉冷 + 清原圖 ≈ 3 行）：`compactions ≥ 1`、行數 ≤ 2×80+8 |

**`runs/gcdemo`（127 輪，cap 800，mock，預設 hot 64 / keep 96）**：120 張入表；熱區 64 / 冷 32 / purged 24（釋放 4.5 KB 小圖）；
`album.tsv` 200 資料行 / 46.7 KB；state.json 75.8 KB（其中 `images` 28.8 KB，比 v1.5 的 45.4 KB 小）；盤上原圖 96 張 / 18.1 KB；
摺疊 244 條 / 37 次壓縮事件，最大 `sent` 714 / `limit` 727；T125 回看 `img-97` 走原圖（56 tokens），T127 回看 `img-1`（已 GC）走錶轉述（120 tokens）。

### 邊界（仍是已知缺口）

- 錶行一圖一行、只增不刪（沒有刪圖 / 歸檔 API，也沒有"使用者主動忘掉某張圖"）；行內容很小（~230 位元組/行，1000 行 ~230 KB 磁碟、0 token）。
- `keys` 是確定性關鍵詞（ASCII 詞 + 中文二元組，取前 8 個），只是索引標籤，不是語義理解；檢索仍是關鍵詞打分，不是向量。
- GC 按「冷優先 + 最近觸碰舊→新」刪，不按檔案大小；一張 50 MB 的圖和一張 190 位元組的小圖權重一樣。
- 熱區 / 原圖上限是 CLI 引數，記在 `state.album`；`verify` 按 state 裡記的這兩個數查超限，不讀當前 CLI 引數。
- 錶轉述（`source=table`）只有摘要這一句，回答不了摘要之外的細節（原圖已刪，這是取捨）；回看次數只記在熱區記錄裡，冷/清理行的 `views` 不持久化（總數仍在 `totals.image_views`）。

## v1.7 相簿分類分割槽：先看分類目錄，一次只讀一類，防「一次讀取就是大爆炸」

一句話：**語義表按 `cat` 分類、每類一個分割槽檔案 `<run>/album/<cat>.tsv`，外加一個每類一行的索引 `_index.tsv`；
`image_find` 先 `mode=cats` 只取目錄（每類一行），再 `cat=<类>` 只開啟那一類去查；一次讀取最多是一類，不會把整庫拖進上下文。**

| 環節 | 做法 | 怎麼驗 |
|---|---|---|
| 分類 `cat` | 每張圖一行帶 `cat`：附件顯式給 `cat` 優先；否則按確定性規則（順序先命中先得）`值班 / 告警 / 发布 / 监控 / 其他`；名字合法化（`[^\w-]` 去掉、≤12 字、空→其他） | `tests_image_cats.py` 規則 8 斷言；`runs/catsdemo` 3 類分佈 |
| 物理分割槽 | `album/<cat>.tsv`（11 列：`w no id sha blob turn touch state cat keys summary`，每類自己的追加日誌）+ `album/_index.tsv`（`cat rows hot cold purged last_turn top_keys`，每類一行） | 12 張 4 類 → 4 個分割槽檔案 + 索引 4 行，每區只有本類；目錄索引 178 位元組 |
| 寫入/壓實 | 每輪只往受影響類別的分割槽追加該圖行（O(1)/輪）；單類資料行 > max(50, 2×該類有效行) 只重寫這一類；索引每輪原子重寫（行數=類數） | `tests_image_table.py` 80 輪壓實仍過；`tests_image_cats.py` 分割槽/索引一致 |
| 分類目錄塊 | `image_find` 帶 `mode: "cats"`（或 `query: "*"`）：只讀 `_index.tsv`，每類一行 `- [发布] 50张 h27 c13 p10 t120 · 标签…`，塊 ≤ `--album-cat-max-tokens`（120）、最多 `--album-cat-max-rows`（8）類，其餘 `…余下 k 类`；不讀分割槽、不展開圖片、不出現 `att://` | `runs/catsdemo` T121：3 類列表 99/120 tokens，`rows_scanned=0`；12 類場景只列 4 類 + 餘下 8 類 |
| 按類檢索 | `image_find` 帶 `cat: "<类>"`（+ `query`）：**只開啟該類分割槽**（`read_album_cat`），命中塊 ≤160 tokens；事件 `rows_scanned` 記實際掃的行數（該類的），其它類的檔案不碰 | `catsdemo` T122 值班掃 45/120、T123 釋出掃 50/120；測試：跨類同詞 `alpha`，帶 `cat=值班` 只命中值班 |
| 按類列最近 | `cat` 給了、沒給 `query`：按 `(touch, no)` 新→舊列該類 top-k | `catsdemo` T124（告警 25 行裡列 2 條 124/160）；測試：編號嚴格降序且全屬該類 |
| 全庫檢索（相容） | 不帶 `cat`：照舊全庫關鍵詞檢索；命中跨類時儘量附一行 `分布：发布 30 · 值班 10 · 告警 5（可带 cat 只看一类）`（加分佈後連一條命中也放不下就不加，不擠佔命中） | `catsdemo` T125：141/160 tokens，分佈含 3 類 |
| 舊錶遷移 | v1.6 單表 `album.tsv`（10 列）續跑 → 啟動時讀舊錶（cat 現算），flush 時寫成分割槽，舊檔案改名 `album_legacy.tsv` 留存；v1.5 state-only 仍可遷 | `tests_image_cats.py`：v1.6 10 列單表續跑 2 輪後 8 張編號連續、`album_legacy.tsv` 在、verify 過 |
| verify 加查 | 每行有 cat；索引類別集合 = 行類別集合；每類 rows/hot/cold/purged 與分割槽一致；分割槽裡的行都屬於該 cat；帶 cat 的檢索命中同 cat；目錄塊 ≤ 上限 | `tests_image_cats.py`：改索引行數 / 刪分割槽 / 塞入他類行 都被 verify 抓到；舊 run 仍 11/11 |

**`runs/catsdemo`（127 輪，cap 800，mock，預設 hot 64 / keep 96）**：120 張入表 → 3 類：釋出 50 / 值班 45 / 告警 25（hot 64 / cold 32 / purged 24）；
`album/` 3 個分割槽 + 索引共 48.4 KB（索引 178 B；資料行 200）；state.json 77.9 KB（`images` 29.0 KB）；
摺疊 246 條 / 38 次壓縮事件；最大 `sent` 671 / `limit` 727；T121 目錄（99/120 tokens，3 類都列出）、T122 值班檢索（159/160，掃 45 行）、
T123 釋出檢索（156/160，掃 50 行）、T124 告警最近（124/160，掃 25 行）、T125 全庫檢索（141/160，分佈 3 類）、T126 回看 `img-97`（原圖）。

### 邊界（v1.7）

- `cat` 是確定性關鍵詞規則，不是語義聚類：一條摘要同時命中多個類別時按規則順序取第一個；分類錯了不會自動糾正（但只是分割槽/目錄標籤，檢索仍可在全庫做）。
- 全庫檢索（不帶 cat）仍會掃全部行（磁碟上合併記憶體表）；要"只讀一類"得由模型先調目錄、再帶 `cat` 調。
- 分割槽後單類壓實閾值是 max(50, 2×該類有效行)：類很多時每個小類各有一份 ≤50 行的日誌尾巴；總量仍是 O(N)。
- 目錄塊預設 120 tokens / 8 類，類多時看不全（看 `…余下 k 类` 計數 + 增大 `--album-cat-max-tokens` / `--album-cat-max-rows` 再取）。
- 分類名就是檔名（已做 `[^\w-]` 清洗），不支援巢狀分類/層級。

## v1.8 provider 預設（OpenAI / Anthropic）+ 歸檔模式（2026-12-29）

- **provider 預設改為 `mock / openai / anthropic`**（原 `mimo` 退役）：
  - `openai`：Chat Completions，任選相容端點改 `OPENAI_BASE_URL`；請求體預設 `max_tokens` + `temperature=0`。
  - `anthropic`：Messages API（`POST {base}/v1/messages`，`x-api-key` + `anthropic-version: 2023-06-01`）；system 單列不混進 messages；
    vision 用 `{"type":"image","source":{"type":"base64",...}}`；usage 歸一：`prompt_tokens = input_tokens + cache_read + cache_creation`，
    `cached` 取 `cache_read_input_tokens`（無則 MISSING），`cached_field` 記 `cache_read_input_tokens`。
  - 平臺欄位差異用環境變數：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`、`GSA_DISABLE_THINKING=1`；不再為每家寫死預設。
- **相簿原圖可歸檔**：`--album-purge-mode archive`（預設 `delete`）：超出 `--album-keep-blobs` 的舊圖從 `images/blobs/` 移到
  `images/archive/`（不刪）；錶行仍標 `purged`（不在原圖快取）；`image_probe` 能讀歸檔（`source=original`）；`export` 打包 archive；
  `verify` 在 archive 模式查歸檔檔案在盤。
- 單測：`tests_p0` 74 條（新增 OpenAI/Anthropic payload、vision block、usage 歸一、cache MISSING 斷言）；`tests_image_table` 12 條；
  `tests_cli` 續跑用例加斷言“恢復後首輪 `ab_continuity=extend`、`prefix_hash` 與上輪一致”。
- 9 個**有狀態** run 複驗 `verify 11/11`（albumdemo / gcdemo 保留為 v1.5/v1.6 歷史快照，走相容路徑；其餘用 v1.8 重跑）；`strict350` 第 1 輪即停、無 `state.json`，不計入 verify。
- **審閱修訂（2026-12-29 二審）**：`R_t` 以 `R_TAIL_EST=0` 顯式計入 `sent_now/plan_fold/Guard`（接工具後須改 real 估算）；視覺摘要 / probe 若走真實視覺模型，是獨立請求，圖片位元組與 usage 單記 `events.vision` / `state.totals.vision_*`，不混入主對話 cap；金絲雀查詢輪錯開埋點輪（T110/T310，重新生成 `tasks.jsonl` 與 `canary.json`，`tasks_sha256=e043393038d92a11…`）。

## 事件欄位（events.jsonl 每行，v1.7+）

| 欄位 | 含義 |
|---|---|
| `sent_tokens` / `sent_est` | **傳送前本地估算**（≤ `limit`） |
| `cap` / `limit` | 硬上限 / 本地估算上限（= `cap / max(1+margin, calib_ratio)`） |
| `api_prompt_tokens` | API 返回的 `prompt_tokens`；mock 下為 `null`（MISSING） |
| `deviation_tokens` / `deviation_pct` | 真實 − 估算；mock 為 `null` |
| `cap_exceeded_by_real_usage` | 真實 `prompt_tokens > cap` 時為 true（必須當事故記） |
| `cached_tokens` / `cached_field` | 只取 API 欄位；無欄位寫 `null`（MISSING）；`cached_field` 記命中哪條對映 |
| `cache_fields_seen` | usage 裡所有含 cache 的鍵（欄位名沒對上時排查用） |
| `folds` / `fold_trigger` | 本輪摺疊條數 / `cap_hard` \| `econ_gate` \| `below_gate` \| `none` |
| `state_card_tokens` / `b_tokens` / `card_overflow` | 卡與 B 的估算，卡是否超硬上限 |
| `degraded` / `cap_escalated` / `cap_before` | Guard 降級路徑與升級記賬 |
| `ab_continuity` / `ab_bytes` | A+B 位元組字首連續性（`first/same/extend/rebuild`；拒發輪為 `-`，如 strict350 第 1 輪）與位元組數 |
| `retries` / `failed_attempts` | 重試次數 / 失敗請求數（**未納入預算**，報告單列） |
| `calib_max_ratio` / `calib_samples` | 當前生效比率與已積累樣本數（<10 時按 1.0） |
| `recall` | `called`、`allowed_tokens`、`injected[{id,pointer,chars,snippet}]`、`missed`、`skipped_budget`、`skipped_in_card`（已在狀態卡、不重複注入）、`injected_tokens`、`untrusted_marked` |
| `probe` | 每個靶子（金絲雀 id 或冷日誌 needle）：`in_state_card / in_recent_b / in_cold / recalled / recall_pointer / in_answer`；`recalled` 只表示「在 `recall.injected` 裡且答案含事實」，**不算回查命中**——已在卡內的金絲雀不再注入（`recall.skipped_in_card`，`recalled=false`），回查命中須疊加 `in_state_card=false` |
| `usage_source` | `simulated`（mock）/ `api_usage`（真實） |
| `tokenizer` | `char` 或 `tiktoken:cl100k_base` |
| `card_unanchored` | 本輪事件落盤時狀態卡里未錨定行數（應恆 0） |
| `images` | `ingested[{id,no,sha,bytes,summary_tokens,summary_source,dedup,set_id,state,cat}]`、`viewed[{id,ok,source,tokens,view_index}]` 或 `{id,ok:false,reason[,attempt]}`、`sets[{id,members,shown,pointer_only,omitted,tokens,chars,turn,cap,max_items}]`、`bytes_sent`（**主對話文字請求**攜帶的原圖位元組，恆 0）、`evicted`（本輪熱區轉冷的 id，v1.6）、`gc={purged,freed_bytes}`（本輪刪掉的原圖，v1.6，沒刪為 `null`）、`album{mode,cat,query,total,hits,shown,omitted,tokens,cap,max_hits,allowed_tokens,missed,reason,cats,cats_total,max_rows,rows_scanned,rows_in_cat,dist}`（僅 `image_find` 輪；`mode` = `cats` / `cat_search` / `cat_list` / `search`，`dist` 為全庫檢索的按類命中分佈） |
| `vision` | 本輪獨立視覺呼叫賬（**成功**呼叫）：`calls`、`image_bytes`、`prompt_tokens`、`completion_tokens`、`total_tokens`；mock 下全 0（讀 fixture）；**不混入主對話 usage / cap**，累計在 `state.totals.vision_*` |
| 計數口徑 | `totals.image_views` = **發起回看次數**（含失敗嘗試）；`vision.calls` = **成功呼叫視覺模型次數**；真真實模式下失敗嘗試會出現 `image_views > vision.calls`，這是預期、不是賬本矛盾（失敗原因記 `images.viewed[].reason`，佔用名額記 `attempt`） |
| `image_probe` | 僅 `image_probe` 輪：`image_id`、`viewed`、`source`（`original` / `table` / `null`）、`detail_hit`（僅原圖細讀時校驗，錶轉述為 `null`） |
| `image_find` | 僅 `image_find` 輪：同 `images.album`（`mode`、`cat`、`query`、`total`、`hits[{id,no,score,tokens}]`、`cats[{cat,rows,hot,cold,purged,last_turn}]`、`cats_total`、`shown`、`omitted`、`tokens`、`cap`、`max_hits`、`missed`、`reason`、`rows_scanned`、`dist`） |

## 本輪結果（全部 mock / simulated）

| 執行 | 輪數 | cap | 摺疊條 / 壓縮事件 | AB extend / rebuild | 超限 | 說明 |
|---|---|---|---|---|---|---|
| smoke10 | 10 | 800 | 0 / 0 | 9 / 0 | 0 | 10 輪不觸發壓縮 |
| tight500 | 10 | 500 | 11 / 1 | 8 / 1 | 0 | 第 10 輪金絲雀已在卡內，跳過注入（`recall.skipped_in_card`） |
| t50 | 50 | 800 | 85 / 8 | 41 / 8 | 0 | 5 次 `econ_gate` + 3 次 `cap_hard` |
| t1000 | 1000 | 800 | 1994 / 379 | 620 / 375 | 0 | 每 100 輪 prompt ≈ 44–53k；T10/110/310/600/1000 金絲雀已在卡內，跳過注入（`recall.skipped_in_card`），T450/700/850/950 冷日誌 probe 各注入 1 條（4/4 命中）；0 次 cap 升級；最大 sent 694/727 |
| strict350 | 0 | 350 | — | — | — | `--degrade stop` 判 `cap_too_tight_for_compaction`，`need_cap=377`；報告「Guard 攔截：1」= 這次停發 |
| imgdemo | 9 | 800 | 0 / 0 | 8 / 0 | 0 | 2 張圖摘要入上下文；T4/T7 各回看原圖 1 次（細讀不寫回）；T8 同圖去重 |
| setdemo | 5 | 800 | 0 / 0 | 4 / 0 | 0 | T1 一次 3 張 → `set-1` 130/200 tokens（3 張全展開）；T3/T4 各回看原圖 1 次 |
| albumdemo | 126 | 800 | 246 / 37 | 88 / 37 | 0 | v1.5 快照（無 album 分割槽，verify 走相容路徑）：120 張入相簿（不佔上下文）；4 次檢索命中 1/1/2 條 + 1 次查不到；T125 回看 `img-97` 1 次；卡片 0 條 `att://`；最大 sent 698/727 |
| gcdemo | 127 | 800 | 244 / 37 | 89 / 37 | 0 | v1.6 快照（舊單表 `album.tsv`）：表 120 行，熱區 64 / 冷 32 / purged 24；檢索同上；T125 原圖回看（56 tokens）、T127 已 GC 的 `img-1` 走錶轉述（120/200 tokens）；狀態卡 0 條 `att://`；最大 sent 714/727 |
| catsdemo | 127 | 800 | 246 / 38 | 88 / 38 | 0 | v1.7：3 類分割槽（釋出 50 / 值班 45 / 告警 25）；T121 目錄 99/120、T122 類內 159/160（掃 45 行）、T123 類內 156/160（掃 50 行）、T124 類內列表 124/160、T125 全庫 141/160（分佈 3 類）；T126 回看 `img-97` |

`tests_p0.py`：**74 條全過**（v1.1 原有的卡預算 / 優先順序 / 對賬 / 標定門檻與滾動視窗 / 快取欄位 5 種對映 /
升級硬頂 / 佈局與 AB 連續性 / 回查上限與 untrusted 標記 / 摺疊水位 / 經濟學門禁，+ v1.2 的錨定 5 條 /
恢復 4 條 / 分詞器 3 條 / 冷 probe 資料 1 條 / v1.8 provider 6 條 / R_t 與視覺獨立賬 5 條）。
`tests_cli.py`：8 條全過（含 `cli verify` 現在 13 條檢查；金絲雀已在卡內時不重複注入 1 條）。
`tests_image.py`：**11 條全過**（摘要入 history、原圖不進；只在 probe 回看且細讀不寫回；同 sha 去重；回看次數/單次 token 硬限；
未知圖拒絕；摘要截斷不超限；verify 11 條；純文字 run 仍 11 條；匯出帶 blob）。
`tests_image_set.py`：**8 條全過**（多圖成集一塊；20 張圖 150 tokens 硬上限；30 張圖不升級/不 blocked；
未展開成員仍可回看；`--image-set-max-tokens 0` 無文字塊；同輪去重只算一個成員；單圖相容 v1.3；verify 與匯出匯入）。
`tests_image_album.py`：**9 條全過**（120 張圖編號連續 + 表 120 行 / 熱區 64 條 / 原圖 96 張 + 上下文不被撐大；`AB-097` / `#42` 精確命中；
檢索塊 ≤ 預算且 ≤ top-k；檢索塊不進 history/cold 的使用者側；查不到 / 預算 0；find → probe 打通；同圖重傳只佔一個編號；
verify 抓編號斷檔與檢索塊洩漏；匯出匯入帶相簿）。
`tests_image_table.py`：**12 條全過**（120 張預設上限 hot 64 / keep 96 / purged 24 且 state 熱區序列化 < 40 KB；錶行 10 列與狀態分佈；
熱區擠出後仍可檢索、冷圖回看仍讀原圖；GC 後 purged 行標 `(t轮·仅表)` 不給 `att://`；已 GC 的 `image_probe` 走錶轉述且不寫 history/cold/卡；
重傳補回原圖同編號；兩段續跑；v1.5 state-only 遷移；verify 抓表缺行 / 熱區上限 / 原圖被刪；80 輪 journal 壓實；30→90 張熱區負載不變；archive 模式移入 `images/archive/` 不刪且回看可讀歸檔）。
`tests_image_cats.py`：**10 條全過**（分類規則與顯式 cat/清洗；12 張 4 類的分割槽檔案+索引+state 統計一致；目錄塊 ≤120 且不掃分割槽/不進 history/cold/卡；
跨類同詞帶 cat 只命中本類且 `rows_scanned`=本類張數；cat 無 query 列最近 top-k 且降序；全庫檢索附分佈；12 類只列 4 類 + 餘下計數；
v1.6 10 列單表遷移；verify 抓索引行數/缺分割槽/串類；匯出匯入帶分割槽）。

> **mock 只證明管道與資料格式**：usage 是估算、`cached` 與 `api_prompt_tokens` 為 MISSING，
> 表裡所有數字均為 `simulated`，**不構成"真實 API 千輪證明"，也不構成"高快取已證明"**。
> 真實結論只看 `--provider openai` 或 `--provider anthropic` 跑出的 `usage_source=api_usage`。

## provider：openai / anthropic（v1.8）

`--provider openai` 是“按 OpenAI Chat Completions 協議發請求”，不是“只能調 OpenAI”；任何相容端點都行：

| 變數 | 預設 | 說明 |
|---|---|---|
| `OPENAI_API_KEY` | — | 必填（真真實模式） |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | 相容端點改這裡（DeepSeek / 矽基流動 / 百鍊 / 智譜 / OpenRouter / MiMo 等） |
| `OPENAI_MODEL` | `gpt-4o-mini` | 模型名 |

`--provider anthropic` 走 Anthropic Messages API：

| 變數 | 預設 | 說明 |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | 必填；放在 `x-api-key` 頭 |
| `ANTHROPIC_BASE_URL` | `https://api.anthropic.com` | 適配代理時改這裡 |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-5` | 模型名 |

要點：
- 請求：`POST {base}/v1/messages`，頭 `x-api-key`、`anthropic-version: 2023-06-01`、`content-type: application/json`；system 單列成 `system` 陣列，不進 messages；尾部 user 訊息 = `D + C（状态卡）`。
- usage 歸一：`prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens`；`completion_tokens = output_tokens`；
  `cached` 取 `cache_read_input_tokens`（無該欄位記 MISSING，不造 0）；`cached_field` 記 `cache_read_input_tokens`。
- 相容平臺差異用環境變數：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`（把請求體裡的 `max_tokens` 改名）、`GSA_DISABLE_THINKING=1`（加 `thinking:{"type":"disabled"}`）。原 MiMo 預設退役後以此方式接入。
- `cached` 候選欄位對映保留 5 種：`prompt_tokens_details.cached_tokens` / `input_tokens_details.cached_tokens` / `prompt_cache_hit_tokens` / `cache_read_input_tokens` / `cached_tokens`。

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

真實 provider 的 `cached_tokens` 必須非 MISSING（0 也算值）；缺欄位看事件裡的 `usage_keys` / `cache_fields_seen` 再補對映。

## P0 狀態

| P0 | 狀態 | 做法 | 怎麼驗 |
|---|---|---|---|
| 1 經濟學門禁 + 狀態卡硬預算 | 已修 | soft/low 雙水位；`(H−L)·d·R > H·coeff` 才主動壓；卡硬上限 + 優先順序裁剪；`cap_too_tight_for_compaction` | `tests_p0.py`；tight500 / strict350 |
| 2 真實 usage 對賬 | 已修（待真實資料） | `sent` 只作傳送前估算；記 `api_prompt_tokens`/偏差；`cap_exceeded_by_real_usage`；標定需 ≥10 樣本 + 滾動視窗；cached 多對映 | `tests_p0.py`；需 real50 產出真實偏差 |
| 3 冷日誌最小回查 | 已修 | probe 輪按金絲雀檢索 cold，片段 ≤500 tokens 且 ≤ 本輪餘量，包 `<retrieved_log>` 標 untrusted，不寫回 B | tight500 / t1000 的 probe 表 |
| 4 Guard 降級出口 | 已修 | `trim_card → escalate_cap（受 max-escalations 与 cap_hard_max 双顶）→ stop`；prefix 變化直接 fail-closed | strict350；`tests_p0.py` 升級硬頂 3 條 |

## 剩餘 Known Bugs（不阻塞 real50）

1. **probe 作答未自動評分**：只記 `in_answer`（事實串是否出現在回覆裡），"答非所問 / 編造"仍需人工看 `answer_excerpt`。
2. **mock 不模擬快取**：`cached_tokens` 恆 MISSING，快取命中只能在 real50 裡看。
3. **重試/失敗請求未入預算**：只記次數；若供應商計費，實際成本會高於報告累計值（報告已單列提示）。
4. **工具尾 R 未實現**：當前任務無工具呼叫；接工具時 R 必須放 D 之後、不寫回 B。
5. **錨定只覆蓋"入卡"**：拒入邏輯已就位（`admit_card_line`），但當前 harness 沒有"模型提案改卡"的輸入通道，
   所以 `card_rejected` 在 mock 裡恆 0——接真實模型後若有"模型建議寫卡"的路徑，要走同一個函式。
6. **單寫鎖不防多程序"讀-改-寫"競爭**：鎖只擋併發寫者；沒做樂觀版本號（state.version）。當前單程序順序跑夠用。
7. **圖片：真實視覺分支未驗**：`call_vision()` 的請求構造與降級路徑已寫、獨立賬欄位（`vision` / `totals.vision_*`）已加，已用本機假 HTTP 服務實測請求構造、usage 與異常降級；真實視覺模型輸出品質仍需真實 key；mock 的摘要是 fixture，不代表視覺模型效果。
8. **圖片：細讀不快取、摘要進 history 後不隨原圖更新**：同一張圖每次 `image_probe` 都重新細讀（受 `--image-max-views` 約束）；
   摘要錯字會跟著文字進 B（與有損摘要同性質）。另：原圖回看**發起即佔次數帽**（`image_views` 先 +1，失敗嘗試也計數，不再繞過 `--image-max-views`）；視覺呼叫異常時不計 `vision` 賬（失敗請求未納入預算，見第 3 條）。
9. **圖片集：只按同一輪合併；未展開成員只有 id+指標**：跨輪累計的圖不會自動歸成同一集；被 `omitted` 的圖在上下文裡沒有摘要文字，
   模型要知道內容得在 `image_probe` 輪迴看（受 `--image-max-views` 約束）。
10. **圖片庫：關鍵詞檢索不是語義檢索**：只按摘要/標籤/編號的關鍵詞命中打分，不給向量、不做同義改寫；
    top-k（預設 5）之外的命中不會出現；要精確找圖得給編號串或 `#序号`。
11. **相簿表只增不刪 + 只有摘要**：`album/<cat>.tsv` 一圖一行、沒有刪圖 / "忘掉某張圖"的介面（原圖可 `archive` 歸檔、但錶行仍保留；圖多了磁碟檔案線性漲，但很小、不進上下文）；
    錶轉述（`source=table`）只有一句摘要，答不了摘要之外的細節；GC 不按檔案大小；冷/清理行的 `views` 不持久化。
12. **分類是規則不是語義**：`cat` 按關鍵詞先命中先得（值班/告警/釋出/監控/其他），可能把同一摘要分到你不想要的類；
    全庫檢索（不帶 cat）仍掃全部行；目錄塊預設 120 tokens / 8 類，類多時看不全；分類名即檔名，不支援層級。
13. **歸檔模式預設關閉，且不解壓縮**：`--album-purge-mode` 預設仍是 `delete`（舊行為）；開 `archive` 只是把原圖移到
    `images/archive/`，磁碟仍隨原圖總數增長（沒有配額/壓縮歸檔/跨 run 去重）；舊 run 的 `state.album.purge_mode` 缺失時按 delete 校驗。

## real50 準備清單（按順序勾）

口徑細則見 `docs/THOUSAND_TURN_PROTOCOL.md` A.7。預註冊方案（三組對照、硬指標、通過門檻）見 [`../docs/REAL50_PREREG.md`](../docs/REAL50_PREREG.zh-TW.md)。

- [ ] 固定 `OPENAI_MODEL` / 溫度（harness 寫死 0）/ provider / 價目表，中途不換
- [ ] 固定引數：`--provider openai` 或 `--provider anthropic`、`--cap 8000`、`--budget-tokens 300000`、`--degrade stop`，輸出到 `runs/real50`（與 mock 目錄分開）。**`--budget-tokens` 僅約束主對話成功響應 usage（不含視覺呼叫）**；視覺呼叫單列 `vision{}` / `totals.vision_*`，次數帽 = 每張新圖摘要 1 次 + 整 run 細讀 ≤ `--image-max-views`（預設 8），真實總賬 = 主對話 + 視覺，報告分列求和（`--vision-budget-tokens` 未實現）
- [ ] 跑前 `python3 tests_p0.py`、`tests_cli.py`、`tests_image.py`、`tests_image_set.py`、`tests_image_album.py`、`tests_image_table.py`、`tests_image_cats.py` 全綠；報告裡記 `harness.py` sha256
- [ ] 跑完看五列：`sent_tokens ≤ limit`（與 `api_prompt_tokens` 對賬）、`deviation_pct` 分佈（**T1–T10 標定前 `calib=1.0` 單獨一組，有低估風險；T11+ 另一組**）、`cached_tokens` 非 MISSING 且記錄 `cached_field`、`cap_exceeded_by_real_usage=0`、`ab_continuity` 的 `rebuild` 是否只出現在壓縮輪
- [ ] 若 `deviation` 大：看 `calib_samples` 是否到 10、`cached_field` 是否命中；若 `cached` 長期 0：先查佈局（rebuild 次數）與快取 TTL（`ts_start` 間隔），再看欄位對映
- [ ] 連續跑，`ts_start` 間隔不要跨過快取 TTL
- [ ] **回查真假分開記**：只有 `recall.injected` 非空 + `pointer` 以 `cold://` 開頭 + `probe.in_state_card == false` + `in_answer == true` 才記真回查；`in_state_card == true` 答對只算狀態卡命中。cap 8000 跑 50 輪若未觸發壓縮，`recall.injected` 為空是預期，報告寫「未驗證」而不是成功/失敗
- [ ] **失敗請求與視覺口徑**：`--budget-tokens` 只覆蓋**主對話**成功響應 usage，不是財務硬上限；報告裡的「失敗/重試請求 N 次（未納入預算）」必須保留，供應商計費時用賬單補記或寫明未計入；視覺呼叫另記 `totals.vision_*`，報告需給出主對話 + 視覺的合計 token 與費用（若本場沒有圖，`vision.calls=0` 也要寫明）
- [ ] probe 輪人工複核 `answer_excerpt`：答對 / 說查不到 / 編造
- [ ] 只有 200/1000 才做回查收益證明：先補「狀態卡里沒有、只在冷日誌裡的舊路徑/舊命令」細節 probe，並加 `--recall-max-tokens 0` 消融對照（開注入答對 + 關注入答不出）

跑完後拆標定視窗的速查（按 `events.jsonl`）：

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
