# real50 預註冊驗證方案（2026-12-29）

> **狀態：預註冊，寫於任何真實 API 呼叫之前。** 目前倉庫仍是 0 條真實 API 資料（`cached_tokens` / `api_prompt_tokens` 全為 `MISSING`）。
> 本檔案先凍結對照、指標與判定，再跑真實 key；跑完只按這裡寫的規則判，不事後挑指標。
> 配套：[`docs/THOUSAND_TURN_PROTOCOL.md`](THOUSAND_TURN_PROTOCOL.zh-TW.md)（協定 A.14 / A.15）與 [`experiments/README.md`](../experiments/README.zh-TW.md) 的 real50 準備清單。

## 1. 外部參考案例（不是 GSA 的成績）

2026-12-29 一張外部 DSH 工作台截圖（DeepSeek-V4.1-Flash High，1829 輪 / 21116 步）顯示：

| 項 | 數值 |
|---|---|
| 總量 | 9285M tokens |
| 總價 | ¥356.77（綜合約 0.0384 元/百萬 token） |
| 輸入 | 未命中 44.5M + 快取命中 9221M（命中率 99.52%） |
| 輸出 | 16.6M（按 token 佔 0.18%） |
| 均值 | 每輪約 5.08M、每步約 0.44M；截圖單輪 2M 約 ¥0.0794 |

這張圖能說明的只有一件事：**高快取命中 + Flash 檔單價 + 低輸出佔比**可以把超長會話的單價壓得很低。
它**不能證明 GSA**，也不得當作 GSA 的成績引用；引用時只能寫「外部參考案例（非本倉庫實測）」。

兩點必須一起說清：

- 便宜幾乎全部來自 99.5% 的快取命中，不是模型白送；命中率一旦掉到 90%，成本會成倍反噬。
- 輸出按 token 只佔 0.18%，但輸出單價高（比快取命中高約兩個數量級），按錢粗估約佔帳單 **9%–15%**，不能當作可忽略項。

## 2. 三組對照（同模型、同價目表、同任務、同參數）

| 組 | 做法 | 作用 |
|---|---|---|
| B0 樸素基線 | 每輪把動態時間/輪次塞進 System，或頻繁改工具表，不做前綴保護 | 展示「前綴不穩」的代價 |
| B1 穩定前綴全量 | 固定前綴、只追加歷史，不裁剪 | 命中率上限參照；GSA 要打的靶子 |
| G GSA | 固定 A/B 只追加；動態 C/R 放尾部；`sent ≤ limit`；超限壓縮；狀態卡 + 冷日誌回查；Guard 停發 | 驗證壓縮/重啟/降級下仍守住前綴與有界 |

注意：G 組因為壓縮會 `rebuild`，**命中率未必高於 B1**；驗收比的是「同任務成本 + 長會話有界 + 可恢復 + Fail-Closed」，不是單看命中率。B1 隨輪數增長必然撞上上限或費用失控，這正是要量出來的。

## 3. 硬指標與判定來源

| 指標 | 欄位 / 來源 | 判定 |
|---|---|---|
| 真實快取命中率 | `cached_tokens / prompt_tokens`（API `usage`） | 只報告，不設勝負線；缺欄位寫 `MISSING`，不填 0 |
| 本地估算偏差 | `api_prompt_tokens` vs `sent_tokens` → `deviation_pct` | 報告分佈；前 10 輪 `calib=1.0` 有低估風險，逐輪盯 |
| 出站有界 | `sent_tokens ≤ limit` | 全部輪必須成立（verify 第 4 條） |
| 真實超限 | `cap_exceeded_by_real_usage` | 必須為 0（verify 第 6 條） |
| 壓縮重建 | `ab_continuity=rebuild` 且 `folds>0` | rebuild 只允許出現在壓縮輪（verify 第 5 條） |
| 重啟 / 匯入首輪 | `run_epoch` 遞增；新 epoch 首輪 `ab_continuity=extend`（壓縮輪才允許 rebuild），`prefix_hash` 與 state 一致 | verify 第 8 條 |
| 快取欄位可見 | `cached_tokens` 非 `MISSING`（真實 provider） | verify 第 7 條 |
| 金絲雀 / 舊事實召回 | 狀態卡錨定、`recall`、冷 probe | 狀態卡錨定見 verify 第 9 條；冷回查 real50 不覆蓋（最早 T450），留給 450+ |
| 成本 | 每輪 / 累計 API `usage` × 公開價目表 | 按「輸入未命中 / 快取命中 / 輸出」三欄分開報，與外部案例同口徑 |
| 任務成功率 | 人工或固定評分表 | 報告，防止「省 token 把活幹廢」 |

## 4. 通過門檻（預註冊）

**硬門檻（任一不過即失敗，不調權重）**

1. `cli verify` 11/11 通過，且第 4 / 5 / 6 / 7 / 8 條在真實資料上被實質觸發，不是空過。
2. 全部輪 `sent_tokens ≤ limit`，`cap_exceeded_by_real_usage = 0`。
3. 真實 provider 的 `cached_tokens` 非 `MISSING`（欄位確實存在並被記下）。
4. `rebuild` 只出現在壓縮輪。
5. 每次重啟 / 匯入後的首輪 `ab_continuity=extend`、`prefix_hash` 與 state 一致、`run_epoch` 遞增。
6. 無計畫外 `prefix_changed` 停發；Guard 停發必須是設計內原因，並留下完整審計事件。

**觀察項（只報告，不設「必須贏」）**

- 命中率、每輪 / 累計成本、`deviation_pct` 分位、壓縮次數 / 重建次數、任務成功率。

**失敗也要留檔**：不通過就寫結果檔案記錄停發輪、原因、實際 usage；不改指標重跑。若要改方案，先改本檔案並升版本。

## 5. 規模與順序

1. **real50**：50 輪、`--cap 8000`、`--budget-tokens 300000`、`--degrade stop` → `runs/real50`。
2. 通過後再做 **200 輪**，看壓縮後的命中與成本。
3. 再做 **450+ 輪**，才覆蓋冷日誌回查與壓縮後命中。
4. 不先衝 90 億 token；先用小規模換真實 `usage` 與快取欄位。

real50 的覆蓋邊界：不覆蓋冷日誌回查（最早冷 probe 在 T450）、不覆蓋圖片 / 圖庫（除非另開圖片組）。50 輪內 `recall.injected` 預期為 0，不代表回查失效。

## 6. 重現指令

```bash
OPENAI_API_KEY=sk-xxx python3 cli.py run --tasks data/tasks.jsonl --turns 50 \
  --cap 8000 --out runs/real50 --provider openai --budget-tokens 300000 --degrade stop
python3 cli.py verify --run runs/real50
```

（`--provider anthropic` 同理；`OPENAI_BASE_URL / OPENAI_MODEL` 可指向任何相容端點。）

## 7. 引用紀律

- 外部截圖只能寫「外部參考案例（非 GSA 實測）」，不貼圖冒充、不混入本倉庫數字。
- 本倉庫在真實 key 跑完前，`mock` 數字一律標 `simulated`，`cached_tokens` / `api_prompt_tokens` 標 `MISSING`。
- 不承諾省錢率、不承諾命中率高於穩定前綴基線；只報實測。

---

> 版本：v1（2026-12-29）。改動本檔案必須同時更新中 / 英 / 繁中 / 法 / 日 / 韓六個版本與 README 文件索引。
