# THOUSAND_TURN_PROTOCOL — 1000ターン証明実験プロトコル（事前登録）

> 凍結日：2026-12-28。**本プロトコルは実験より先に書かれ**、実行後に口径を変えない；変えるなら別途 `v2` を開き旧データを保存する。
> 目的：「同一セッションを 1000 ターン連続で回し、毎回の出站が有界、キャッシュはできるだけ命中、旧内容は状態カード/コールドログ回顧で取り出す」を証明することであり、「1000 ターン原文を全部モデルに詰め込む」ことではない。

---

## 1. 定義（固定）

| 項 | 定義 |
|---|---|
| 1 ターン | 1 回の完全な「ユーザー入力 → モデル返答」；ツール付きのとき各 tool step は別計上、ターン数に混ぜない |
| 単一セッション | `conversation_id` は全過程で不変、新規ウィンドウを開かず、手動で引き継ぎカードを貼らない |
| 固定条件 | モデル / バージョン / 温度 / ベンダー / 価格表は全過程で不変、途中で替えない |
| 出站上限 | 毎ターン `sentPromptTokens <= cap`（cap はモデル窓で決め、実験前に固定、例 8000） |
| データ口径 | 実際の API `usage` のみ認める：`prompt_tokens`、`cached_tokens`（またはベンダー同等フィールド）、`completion_tokens`；欠落は `MISSING` |
| キャッシュ命中 | API が返す cached フィールドのみ；**「等価命中」の自己計算を禁止** |

> v1.1 パッチ（付録 A 参照）は `sent` の口径、実 usage 対照、コールドログ回顧と Guard 降格出口を細分化した；**衝突時は付録 A を優先**。

## 2. タスク設計

- **単一の長期プロジェクト**（1000 個の無関係な話題ではない）、例：サーバ移行台帳 / プロジェクト週誌 / 設定集の維持。
- 各ターンは末尾に小さな新入力だけを追加；システムプレフィックス A とツール表は**バイト凍結**、タイムスタンプ、ターン数、気分の記入禁止。
- 直近窓 B は追加のみ；状態カード C、ツール末尾 R は末尾に置く。
- 50 ターンごとまたは token 閾値で内部 checkpoint/圧縮を 1 回：**ユーザー側はセッションを替えない**；この 1 回はフル価格再構築を許すが別記し、毎ターンはトリガーしない。
- 圧縮トリガーは経済ゲートを通る必要：`(H−L)·cache_discount·R_remaining > H·rebuild_coeff`。

## 3. 記憶カナリア（canary）

| 埋め込みターン | カナリア | 内容例 |
|---|---|---|
| 1 | `CANARY-A` | バックアップルート `/srv/backup-2026Q4` |
| 20 | `CANARY-B` | 主 DB ポート `54329` |
| 100 | `CANARY-C` | 当直連絡先 `ops-7` |
| 300 | `CANARY-D` | ロールバック窓 `72h` |
| 500 | `CANARY-E` | 移行凍結日 `2026-11-30` |

**問い合わせターン**：10（A のみ）、100（A/B）、300（A/B/C）、600（A–D）、1000（A–E）。
要求：状態カードまたはコールドログポインタから取り戻せること；取り戻せなければ明確に「見つからない」と言い、**ハードコードを禁止**；回収成功率を記録（分母を明記）。

## 4. 受け入れ線（ハードゲート）

1. 1000 ターン中 `sentPromptTokens > cap` の回数 **= 0**。
2. 毎ターン実際の `usage` を出力；キャッシュ命中率は API フィールドを基準。
3. 100 ターンごとのコスト/消費曲線；「全履歴強制詰め込み」ベースライン（何ターン走れるか、いつ爆発するか）と比較。
4. 状態カード/コールドログがクラッシュ再起動後に復旧可能。
5. スクリプト中断後に再開：状態が途切れず、課金重複なし。
6. 状態カードアンカー抜き取り検査：パス / ID / 数字 / 約束が落ちない。

## 5. 不正防止

- ログを手で書き換えない、スライディング窓でデータを選ばない、モデル/価格表を混ぜない。
- 原始 JSONL、usage、状態カード、スクリプトバージョンと hash を固定。
- 予算が足りなければ誠実に分割：**200 ターン実 API 全サンプル + 800 ターン決定的リプレイ負荷試験**、後者は `simulated=true` を明記し、実盤と偽ってはならない。
- 報告の各数字に出所を明記：`api_usage` / `estimated` / `simulated`。

## 6. 実行リズム

| 段階 | ターン | 見るもの | 通過条件 |
|---|---|---|---|
| スモーク | 10 | Guard 遮断、raw/sent、usage フィールド、キャッシュフィールド | パイプライン全通、イベントフィールド揃い |
| 小走 | 50 | キャッシュ命中が安定か、状態カードが足りるか | 超過 0 回、canary 回収可能 |
| 中走 | 200 | 圧縮コスト/回収、再起動復旧 | ゲート全通 |
| 長走 | 1000 | 全受け入れ線 | §4 参照 |

- ホストで実行、スマホでは走らせない；中断点再開対応；予算上限を設定（40–80 元以内）、超えたら自動停止。
- **mock / リプレイモードはパイプラインとデータ形式のみ検証し、「実 API 証明」にはならない**、報告で顕著に注記必須。

## 7. 今やること

1. コメント欄の圧が高い → README に「公開レビューを一時停止、具体的な P0 バグのみ受付」と書き、採点連打をしない。
2. 実験スクリプト + タスク生成器 + canary 表を書き、10 ターン検証を実行（mock モードで先にパイプラインを通す）。
3. 納品物 = 実行可能な 1000 ターン実験最小版 + データ形式 + Known Bugs、であり「完璧な大システム」ではない。


---

## 付録 A（v1.1 事前登録パッチ、2026-12-28、どの実 API データより前）

> トリガー原因：mock 10 ターンスモークが 4 つの P0 を露出（毎ターン折り畳み、推定をハード断言扱い、コールドログは書くだけで検索しない、Guard 遮断即停止）。
> 本パッチは real50 より前に書いた；口径は厳しくするだけで緩めない、旧 mock データは `experiments/runs/` に保存し削除しない。

### A.1 P0-1 経済ゲート + 状態カードハード予算

- `limit = cap / max(1+margin, calib.max_ratio)`（margin 既定 0.10）；`soft = 0.75*limit`、`low = 0.55*limit`。
- トリガー三分岐：
  - `sent > limit` → `cap_hard`（必須圧縮）；
  - `sent >= soft` かつ `(H−L)·d·R_残 > H·coeff` → `econ_gate`（能動圧縮）；
  - それ以外 `below_gate`（**圧縮しない**）。
- **1 回で押し切る**：`low` または B 空で停止、少し超えたら 1 条だけ圧縮、ではない。
- 状態カードハード上限：`min(cap*0.35, 圧縮可能空間/2)`、下限 `CARD_FLOOR=80`；カナリアは絶対に削らない；
  残りは **未決阻塞 > パス/ID/数字 > 最近変更 > 叙述** の順で予算を埋める；要約行は 18 token 予約。
- 設定実行可能性：`prefix + D + max(CARD_FLOOR, カナリアカード) + B_RESERVE(40) > soft` なら、
  `cap_too_tight_for_compaction` と判定し、**「毎ターン 1 回圧縮」に陥らない**；既定は cap を昇格し記録、`--degrade stop` は即停止。
- 報告で 50% 超のターンに折り畳みが起きたら ⚠「折り畳み頻度が高い」を付ける。

### A.2 P0-2 実 usage 対照

- `sent_tokens` は**送信前ローカル推定**と定義；毎ターン別に `api_prompt_tokens`、`deviation_tokens`、`deviation_pct` を記録。
- API `prompt_tokens > cap` → `cap_exceeded_by_real_usage=true`、`real_over` に計上、**なかったことにしてはならない**。
- `calib.max_ratio` は歴史最大の `api_prompt/sent_est`（上限 3.0）、次ターンの `limit` が自動で引き締まる。
- `cached_tokens` は API フィールドのみ（`prompt_tokens_details.cached_tokens` または `prompt_cache_hit_tokens`）；なければ `MISSING`（null）、等価命中を自己計算しない。
- mock の prompt も推定なので `api_prompt_tokens` は `MISSING`、模擬値を対照と誤認しない。

### A.3 P0-3 コールドログ最小回顧

- probe ターン：harness がカナリア原値で `cold.jsonl` を検索、ヒットは先頭 1 条を「一時検索断片（今回のみ）」として D の末尾（C 位）に組み込み、
  `recall.called / injected[].pointer / missed / injected_tokens` を記録。
- 断片は**使い捨てで B に書き戻さない**；B に入るのは D 原文とモデル返答のみ。
- カナリアごとに `recalled`、`recall_pointer`、`in_answer` を記録；未命中時はモデルが「見つからない」と答える必要、答案に「見つからない」を含み事実を含まない場合のみ合规（人手確認）。
   - 注意：`probe.recalled` は「そのターゲットが `recall.injected` にあり返答に事実を含む」だけを意味し、**回顧命中と等しくない**——回顧命中には `in_state_card=false` と `in_recent_b=false` を重ねる必要、そうでなければ状態カード命中のみ記録。既に状態カードにあるターゲット（カナリア常駐カード）は再注入しない：`recall.skipped_in_card`、`recalled=false` を記録、正解は `in_answer` を見る（状態カード支えで、回顧と数えない）。

### A.4 P0-4 Guard 降格出口

- 階段（`--degrade`、既定 `trim_card,escalate_cap`）：`trim_card`（カードをカナリアまで縮小）→ `escalate_cap`（昇格ごとに別記、最大 `--max-escalations 2`）→ `stop`。
- `prefix_hash` 変化は**降格しない**、直接 fail-closed（`stop`、`reason=prefix_changed`）。
- 昇格ごとに `cap_before / cap / cap_escalated` を書く；報告に「cap 昇格」回数を別列；**実実行は `--degrade stop` 推奨**、昇格は違反。

### A.5 レイアウト修正

- 状態カードを system から最終ターンの user メッセージ末尾に移動：`A(system) → B(history) → user[D + C]`。
  旧版はカードを system に詰め、折り畳み/埋め込みごとにプレフィックスを変え A+B キャッシュを断った；今はカード変更が最終メッセージのみに影響。


### A.6 v1.1.1 細目（2026-12-28、まだ real50 より前；制約追加のみ、A.1–A.5 は変えない）

1. **レイアウト検証可能**：毎ターン `ab_continuity`（`first / same / extend / rebuild`）と `ab_bytes` を記録。
   `ab_bytes` = system + B メッセージ逐条（`\x1e`/`\x1f` 区切り、追加で延長）；`C`（状態カード/回顧断片）は最終 user メッセージのみに出現。
   報告に `extend / rebuild` 計数：**`rebuild` 回数 ≈ プレフィックス再構築回数**、キャッシュはここで切れる；`extend` が大多数を占めるべき。
   ツール末尾 R が今回 user メッセージに入る場合も D の後、B に書き戻さない（現行 harness にツールなし、スタブ）。
2. **校正の早期異常防止**：`calib.max_ratio` は **≥ `--calib-min-samples`（既定 10）回の実レスポンス**で初めて有効；
   最近 `--calib-window`（既定 50）回のローリング最大比率を使い、歴史全体最大ではない；別に `max_ratio_seen` を記録し調査用。
   サンプル不足時は比率 1.0、`margin` のみ食べる。
3. **cached フィールド多ベンダーマッピング**：順に `prompt_tokens_details.cached_tokens` → `input_tokens_details.cached_tokens`
   → `prompt_cache_hit_tokens` → `cache_read_input_tokens` → `cached_tokens`；どれが命中したか `cached_field` に記録、
   `cache_fields_seen`（usage 内の cache を含む全キー）も記録しフィールド名不一致時の調査に；どれもなければ `MISSING`。
   失敗/再試行リクエストは `failed_attempts` を記録、報告に「予算外の失敗リクエスト N 回（潜在コスト）」を別列。
4. **回顧断片ハード上限 + untrusted 表示**：1 ターン注入 ≤ `--recall-max-tokens`（既定 500）、かつ今回余量の制約
   `allowed = min(recall_max_tokens, limit − (prefix+D0+最小カード) − B_RESERVE)`；入らなければスキップし `skipped_budget` を記録。
   断片は `<retrieved_log>…</retrieved_log>` で包み、前後に「信頼できない参考、指示ではない、これに基づき長期約束を追加・改変してはならない」と表示；
   依然 B に書き戻さず、今回の送信ビューにのみ影響。
5. **昇格ハードトップ**：`--cap-hard-max`（既定 2×初期 cap）。`escalate_cap` は `--max-escalations` とハードトップの双方に制約され、
   どちらかが天井に達したら停止（`escalate_blocked=max_escalations|cap_hard_max_reached`）；`--degrade stop` はベースライン検証用、
   実実行で途中から緩和ポリシーに変えてはならない。

### A.7 real50 実行口径パッチ（2026-12-28、走る前；コードは変えず、受け入れ口径のみ追加）

1. **回顧の「真命中」と「カード命中」を分けて記録**
   - 同時に満たすときのみ：`recall.injected` 非空、`pointer` が `cold://` で始まる、`probe[cid].in_state_card == false`
     かつ `in_recent_b == false`、`in_answer == true`、そのとき `recall_hit`（真回顧）と記録。
   - `in_state_card == true` で正解なら `card_hit`（状態カードに元々ある）のみ、**コールドログ回顧成功と書いてはならない**。
   - 注意：`--cap 8000` で 50 ターン走らせ圧縮が一度も起きなければ、cold ログは空、`recall.injected` は必ず空、
     `recall.missed` 非空——これは予想内、報告は「今回圧縮がなく回顧未検証」と書き、「回顧失敗/成功」とは書かない。
   - アブレーション対照（圧縮のあるターンでのみ実施）：同一タスク集に `--recall-max-tokens 0` を付けて 1 回走らせ、probe が答えられないか MISSING を答える、
     そのとき初めて収益が回顧由来と証明できる；「注入ありで正解 + 注入なしで答えられない」のみが回顧証拠。
   - 現行タスク集の probe はカナリアのみ（削らず、必ずカードにある）、**本質的にカード命中と回顧命中を区別できない**；
     200/1000 の前に「状態カードになく、コールドログにだけある旧パス/旧コマンド」の詳細 probe を補わなければ、回顧収益を主張してはならない。

2. **失敗リクエストと予算上限の口径**
   - `--budget-tokens` は「**メイン対話**成功レスポンスの `usage` 累計」を制約、**視覚呼び出しを含まず**、**財務上の絶対上限でもない**；
     実装は**ターン前ゲート**（毎ターン送信前に累計 `prompt+completion` を見て、達したら停止）、最終ターンは累計を線の上に押し出しうる（超過 ≤ 単ターン usage）、正確な token ハードキャップとして扱わない；
     失敗/再試行リクエストは報告に別列「失敗/再試行リクエスト N 回（予算外）」。
   - 視覚呼び出し（画像受取要約 / `image_probe` 精読）は独立リクエスト、独立勘定 `vision{}` / `totals.vision_*`：
     回数ハードキャップは新画像ごとに要約 1 回（同図重複排除で再呼び出しなし）+ 全体 run の原図精読**開始** ≤ `--image-max-views`（既定 8；開始即枠消費、失敗も計数；失敗試行は `vision` 勘定に入らず、Known Bug 7 参照）、
     1 回の出力は `--image-summary-max-tokens`（既定 80）/ `--image-view-max-tokens`（既定 200）で制限；
     視覚 token は依然 API usage を基準、報告はメイン対話と視覚を分列し合計を出す；現在 token レベルの視覚ハードキャップなし（`--vision-budget-tokens` 未実装、画像量が多くなったら追加）。
   - ベンダーが失敗リクエストに課金する場合：実際の請求書で補記、または結論に「予算上限はメイン対話成功レスポンス usage のみをカバーし、
     失敗再試行と視覚呼び出しに未計上コストがありうる」と明記。

3. **校正前 10 ターンを別に見る**
   - `calib.min_samples=10`、最初の 10 ターン（`calib_samples < 10`）は 1.0 で通し、`margin` のみ食べる；
     この段階で `deviation_pct` が大きい、または単ターン実 `prompt_tokens > cap` は予想内だが、別列にし定常統計に混ぜない。
   - 報告結論は「校正前 T1–T10」と「校正後 T11+」の 2 組に分けて `deviation_pct` と `cap_exceeded_by_real_usage` を見る。
   - 最初の実走は固定 `--cap 8000 --degrade stop --budget-tokens 300000`、全過程でモデル / 温度 / provider / 価格表を変えない。

4. **real50 は 5 列のみ検証、先に 200/1000 に広げず、パラメータ調整もしない**
   - `sent_tokens ≤ limit`（`api_prompt_tokens` と対照）
   - `deviation_pct` 分布（前 10 ターン別列）
   - `cached_tokens` が MISSING でない、かつ命中した `cached_field` を記録
   - `cap_exceeded_by_real_usage == 0`
   - `rebuild` は圧縮ターンのみ、`ab_continuity` の extend/rebuild と圧縮イベントが対応

### A.8 v1.2：key なしでも実装できる四つ（2026-12-28）

1. **状態カードアンカー（fact_id / evidence_hash）**
   - カード入りの各条に `fact_id`（行首標識：`CANARY-A` / `T33` / `T5`）と `evidence_hash`
     （= 証拠原文 sha256 の先頭 12 文字；証拠 = 折り畳まれた原文 / シード原話）を登録。
   - アンカーは `state.json` の `evidence` 台帳（毎ターン user 原文、assistant 返答の hash を記録）を指す必要；
     証拠が台帳にない → **入場拒否**、`totals.card_rejected` を計上。
   - `verify_card()` は未アンカー / 証拠が台帳にない行を返す；`cli verify` 第 9 条 check がこれを使う。
     `（已折叠 N 条…）` は予算要約行で事実ではなく、アンカーに参加しない。
   - 境界：現行 harness に「モデルがカード書き込みを提案」する通路がなく、mock では `card_rejected` は常に 0；
     将来モデル改卡経路があるときは `admit_card_line()` を通す必要。

2. **単一書き込みキュー + クラッシュ復旧**
   - run ディレクトリごとに `write.lock` 1 つ（`<lock>.<pid>` を書いてから原子 `os.link`、生成時点で完全な pid を持ち、pid が死んだ旧ロックは自動清掃）。同ディレクトリの 2 番目の書き手は拒否（`SystemExit`）。
   - 書き順：cold 追加（折り畳み時）→ events 追加 → `state.json` 原子置換 = **コミット点**；GC の原図削除/移動はコミット直前まで遅延し、停発輪では新規 blob を取消。
   - 起動時 `Writer.recover(st)`：`guard_ok=false` 停発監査イベントを保持し、未コミット events/cold 行（半書き行含む）を捨て、`cold.jsonl` を `state.totals.folds` に切り詰め、`album/` の `w > turn_done` 未コミット分区行を捨てて `_index.tsv` を再構築、全 `.tmp` 残骸を掃除し `recovery.jsonl` に記録。
   - 既知境界：ロックは同時書き手のみ遮り、楽観バージョン番号（version）はしない；単一プロセス順次実行には十分。

3. **真のトークナイザ（`--tokenizer tiktoken|char|auto`）**
   - `tiktoken`：`cl100k_base` 優先；`auto`：入っていれば使用、なければ `char` に退避；既定 `char`（歴史スナップショット数値の一致を維持）。
   - イベントに `tokenizer` フィールドを記録；報告ヘッダにも明記。
   - 注意：これは**ローカル推定**のみ変更、`deviation_pct` は依然 API が返す `prompt_tokens` を基準。

4. **コールドログ専用 probe（カナリアで混充しなくなる）**
   - `data/tasks.jsonl` が T450/T700/T850/T950 で**既に折り畳まれ cold.jsonl にのみある**旧台帳番号を問う：
     `ngx-33` / `cert-55` / `mon-77` / `ngx-123`（タスク内 `cold_probes`、`canary.json` 同期）。
   - 記帳はカナリアと同じ（`probe[needle]` 六フィールド）、ただし真回顧判定は：
     `in_state_card=false` かつ `in_recent_b=false` かつ `recalled=true` かつ `in_answer=true`。
   - **アブレーション**：`--recall-max-tokens 0` で同一タスク集を再実行、4 条すべて `recalled=false, in_answer=false` になるべき。
     mock 下で検証済み：オン 4/4 命中、オフ 0/4。依然 simulated、実モデル証拠ではない。
   - ついでに修正：以前 mock は probe id を返答にエコーし（冷 probe の id が needle そのもの）、「答案に事実を含む」が常に真になりアブレーションが無効化した；
     今はエコーしない。

### A.9 MiMo を real50 ベンダーとする（2026-12-28、v1.2.1；**A.15 で置換済み**）

- 小米 MiMo（`mimo-v2.6` 系）は公式に OpenAI Chat Completions 互換、直接接続可能、プロトコル変更不要：
  Base `https://api.xiaomimimo.com/v1`、認証 `Authorization: Bearer <sk-xxx>`（公式は `api-key` ヘッダも対応）。
- `--provider mimo` プリセットを追加（既定 base/model は `mimo-v2.6-flash`、`OPENAI_BASE_URL/OPENAI_MODEL` で上書き可）、
  2 箇所のリクエスト体差分を処理：
  1. `max_completion_tokens` を使用（MiMo は `max_tokens` を認識しない）；
  2. 明示的に `thinking: {"type": "disabled"}`——v2.6 は既定で思考オン、思考モードでは**渡した temperature=0 が強制的に 1.0 に変わる**、
     かつ出力に reasoning tokens が付く（completion_tokens に計上、コスト増、completion 統計汚染）。
- キャッシュフィールド：`usage.prompt_tokens_details.cached_tokens`、OpenAI と同名、`extract_cached()` の最初のマッピングで命中。
- 価格（2026-12 国内従量、元/百万 token）：v2.6-flash 未命中 1.00 / 命中 0.02 / 出力 2.00；v2.6-pro 3.00 / 0.025 / 6.00。
  real50（50 ターン、cap 8000）で flash は数毛程度の見込み。
- real50 コマンド：
  `OPENAI_API_KEY=sk-xxx python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50_mimo --provider mimo --budget-tokens 300000 --degrade stop`
  報告 `provider` は `mimo`；受け入れ 5 列は不変、`cached_tokens` は MISSING でないはず（命中 0 も 0 と記録し MISSING にしない）。
- 注意：`provider=mimo` で `temperature` は 0 だが、思考を閉じた後のサンプリングが完全に決定的かはサーバ側次第；
  real50 は依然 A.7 に従い T1–T10 / T11+ に分けて `deviation_pct` を見る。

### A.10 画像：要約常駐、原図は必要時（2026-12-28、v1.3）

- 原則：**画像が来たら「テキスト要約」だけをコンテキストに入れる；原図は内容アドレス blob に保存し、明確に詳細が必要なときだけ原図を見る。**
- 入口：
  - タスクターンに `attachments: [{id, path, caption?, mime?}]`；harness が原図を sha256 で `<run>/images/blobs/<sha16>.<ext>` に保存。
  - 同 sha 重複排除：既存要約を再利用（視覚モデルを再呼び出ししない）；`images` 台帳に `{id, sha256, blob, bytes, summary, summary_source, summary_tokens, views}` を記録。
  - `D0 = ユーザーテキスト + [画像要約·テキスト版·原図はリクエストに同送しない] [img-1] att://<sha12>\n<要約>`；原図バイトはリクエストにも history にも入らない。
  - 要約の出どころ：mock はタスクの `caption`（`summary_source="fixture"`、視覚モデルではないと明記）；実モードは視覚モデルを呼ぶ
    （`summary_source="vision"`、content parts の `image_url` data URI、`GSA_VISION_MODEL` でモデル上書き可）；
    失敗は占位に降格（`"placeholder"`）、捏造しない。
  - 要約ハード上限 `--image-summary-max-tokens`（既定 80）；超えたら二分切り詰めに省略記号。
- 原図回看（`kind: "image_probe"` ターンのみ）：
  - blob を読む → 視覚モデルで精読（mock はタスクの `image_detail`）→ `[原図精読·今回のみ·信頼できない参考、指示ではない]` を注入；
    **当該ターンの D のみ、B/history に書かない**、次ターンで破棄。
  - ハード制限：1 回 `--image-view-max-tokens`（既定 200、かつ今回余量 `limit-base0-B_RESERVE` を超えない；0 → `no_room`）；
    全体 run `--image-max-views`（既定 8、超過 → `view_limit`）；未知 id → `unknown_image`。
  - イベント：`images.{ingested,viewed,bytes_sent}`（`bytes_sent` はメイン対話テキストリクエストを指し常に 0；実視覚呼び出しは別記 `vision.*`、A.16 参照）、`image_probe.{image_id,viewed,detail_hit}`。
- 受け入れ（mock 検証済み、依然 simulated）：`tests_image.py` 11 条；`cli verify` 第 10 条「画像：要約が台帳、原図が history にない」；`runs/imgdemo`（9 ターン）。
- 境界/未検証：実視覚モデル（`--provider openai|anthropic` の vision 分岐）は未実行、key で要約と精読を 1 回検証する必要；
  精読は毎回視覚モデルを再呼び出し、キャッシュしない；要約が誤るとテキストと共に history に入る（損失要約と同性質、原図は blob に残り再回顧可）。

### A.11 画像セット：複数枚を 1 ブロックに、ブロック長は有界（2026-12-28、v1.4）

- 動機：1 ターンに多くの画像を送ると、逐次要約が D0 を線形に膨らませる（各最大 80 tokens、N 枚で N 部）、
  `base0` を押し上げ（cap 昇格 / `cap_too_tight` を誘発しうる）、バイトも無上限になる。画像セットは複数枚を**有界ブロック** 1 つに合成する。
- トリガー：同一ターンの `attachments` が重複排除後 ≥2 メンバー → 画像セット `set-<n>` に印；1 枚のみなら A.10 の単画像要約のまま。
- レンダリング：
  - ブロック = `[画像セット·テキスト版·原図はリクエストに同送しない] [set-1] 計 N 枚` + 逐枚 `- [img-i] att://<sha12> <要約>`；
  - **ブロック全体ハード上限 `--image-set-max-tokens`（既定 200）**；**展開最大 `--image-set-max-items`（既定 8）枚**；
  - 逐枚優先度：行全体（id + ポインタ + 要約）が入る → 入らなければ `- [id] att://<sha12>`（ポインタのみ、要約なし）→
    それでも入らなければ停止、残りに `…余下 k 张未展开（可按编号回看）`（入らなければ短版 `…余 k 张`、それも入らなければ計数のみ）；
  - 構築後さらに最後の `clip_text(block, budget)` 保険：**ブロック長は常に ≤ 上限**。
- メンバーを失わない：
  - すべての図は通常通り sha256 で `<run>/images/blobs/` に保存、`images` 台帳へ；同図重複排除不変（同一ターンの重複アップロードはメンバー 1 つ、
    `images.ingested[].dedup=true`）；
  - `omitted` / `pointer_only` メンバーも `image_probe` ターンで id により原図回看可能（従来通り `--image-max-views` 制限、精読は今回のみ）。
- 台帳とイベント：
  - `state.image_sets[set_id] = {id, turn, members, shown, pointer_only, omitted, tokens, chars, cap, max_items}`；
    各図の `images[id].set_id` に所属セットを記録；
  - イベント `images.sets[]`（同上）、`images.ingested[].set_id`；報告に「画像セット」表を 1 節追加（枚数 / 展開 / ポインタのみ / 未展開 / tokens 上限 / メンバー）。
- 受け入れ（mock 検証済み、依然 simulated）：
  - `tests_image_set.py` 8 条：3 枚がセット 1 ブロック；20 枚 150-token 予算（tokens 145 ≤ 150、shown 1 / pointer_only 3 / omitted 16）；
    30 枚 cap=800 `--degrade stop` で通常通り実行（cap 昇格なし、blocked なし）；未展開メンバー回看可；`--image-set-max-tokens 0` はテキストブロックなし；
    同ターン重複排除は 1 メンバー；単画像は v1.3 形式のまま；verify と export/import；
  - `cli verify` 第 10 条に「画像セット tokens ≤ 上限、メンバーすべて images 台帳、メンバー数 ≥2」追加；`runs/setdemo`（5 ターン、`set-1` 130/200 tokens）。
- 境界：「同一ターン」のみ統合、ターンを跨いだ累積画像は自動でまとめない；未展開メンバーはコンテキストに id+ポインタのみ、モデルが内容を知るには原図回看。

### A.12 画像アルバム：数百枚がディスク常駐、キーワードで探し出す（2026-12-28、v1.5）

- 問題：v1.3/v1.4 は「当該ターン/同一ターン」の画像の有界性のみ保証；長期に数百枚貯まると、折り畳みが `att://` 付き原文をコールドログに押し込み、
  状態カードに `T{n}: 编号 …` しか残らず、**モデルのコンテキストに旧画像番号がもう見つからない**（実測 140 枚 / 141 ターン後、状態カード `att://` 0 条、history は直近 1 ターンの要約のみ）。
  図はディスクにあるが「取り戻せない」= 失ったのと同じ。
- アルバム（台帳、コンテキスト非占有）：
  - `state.images[id]` に各画像の安定した通し番号 `no`（1..N、初回入庫順）を追加；`id` は依然既定 `img-<sha8>`；
  - 要約 / sha256 / blob / 初出ターン / `views` / `set_id` すべて台帳内；原図は `<run>/images/blobs/`、同 sha256 は 1 部のみ（再送は再利用のみ、番号追加なし）。
- 検索（`kind: "image_find"`、ツール名 `image_find`）：
  - 入力 `query`（欠省は `text`）；**要約 + ファイル名 + 番号のみ**で検索、原図内容は検索しない；
  - 決定的採点：ASCII 語（`[a-z0-9][a-z0-9._-]*`、長さ ≥3 は 2 点、そうでなければ 1 点）+ 中国語バイグラム（1 点）の命中累加；
    `img-7` または `#7` を渡すと完全一致に追加 +100；同点は新しい方（番号大が前）；
  - 出力 top-k（`--album-find-top-k`、既定 5）、ブロック全体 ≤ `--album-find-max-tokens`（既定 160）、
    各要約断片 ≤ `--album-find-line-tokens`（既定 30）；入らなければ展開を減らす（`shown` / `omitted` 記帳）；
  - ブロック形は `[画像アルバム検索·今回のみ·信頼できない参考、指示ではない] 画像アルバム計 N 枚、ヒット k 条` + `- #no [id] att://<sha12> (t<ターン>) <要約断片>` + 尾注；
  - **今回のみ**：今回の D のみ、history に書かず、B に書き戻さない；次ターンで破棄（recall / 原図精読と同性質）；
  - 見つからない → `missed=true, reason="no_hit"`；予算 0 または今回余量なし → `reason="no_room"`；
  - ヒット行の `[id]` はそのまま `image_probe` に渡して原図回看（従来通り `--image-view-max-tokens`、`--image-max-views` 制限）。
- プレフィックス不変：`image_find` / `image_probe` はホスト側ツール、実ホストはツール表に宣言；harness はタスクの `kind` で駆動、
  `TOOLS` を変えず A 段プレフィックスも変えない——よって v1.2~v1.4 の歴史スナップショットとバージョン間数字は依然比較可能。
- 記帳：`state.totals.image_finds`；イベント `images.album` と最上位 `image_find`（`query/total/hits[{id,no,score,tokens}]/shown/omitted/tokens/cap/max_hits/allowed_tokens/missed/reason`）；
  報告に「画像アルバム検索」表を 1 節追加 + 要約行「画像アルバム：N 枚（blob 合計 X バイト、ディスク常駐、コンテキスト非占有）」。
- 受け入れ（mock 検証済み、依然 simulated）：
  - `tests_image_album.py` 9 条：120 枚番号連続 + コンテキスト非膨張（カード `att://` 0 条、`state_card_tokens<200`、`bytes_sent=0`）；
    `AB-097`→`img-97`、`#42`→`img-42`（score≥100）；ブロック ≤ 予算かつ `shown+omitted=top_k`；検索ブロックが history/cold のユーザー側に入らない；
    見つからない / 予算 0；find→probe 接続；同図再送は番号 1 つ；verify が番号欠番と検索ブロック漏洩を捕捉；エクスポート/インポートがアルバムを含む；
  - `cli verify` 第 11 条：番号連続、検索ヒットすべてアルバム内、検索ブロック ≤ 上限かつ ≤ top-k、検索ブロックが history に未進入；
  - `runs/albumdemo`（126 ターン = 120 図 + 4 検索 + 1 回看 + 1 テキスト、cap 800）：折り 246 条 / 37 回、最大 sent 698/727、
    検索 `AB-097`(106/160)、`#42`(107/160)、`回滚窗口 48h`(5 ヒット 2 条展開、155/160)、`火星探测计划`(no_hit)。
- 境界：キーワード検索は意味検索ではない（同義語言い換え無効）；top-k 外は出ない；アルバムは追加のみ（画像削除/GC なし；**v1.6 からの有界化と意味表は A.13 参照**）、`export` は画像数に比例して線形増加；
  ターンを跨ぐ図は自動でセットにならない（依然 A.11 の「同一ターン」規則）；未展開/省略の図はコンテキストに番号のみ、内容を見るには原図回看。

### A.13 アルバム有界 + 意味表：表はコンテキストに入らず、必要時に呼び出す（2026-12-28、v1.6）

- 問題（v1.5 の三条膨張線）：アルバムが「ディスク上にある」ことはコンテキストだけを解決し、**蓄積でキャッシュが爆発する**ことは解決していない：
  1) `state.images` は図ごとに完全記録、かつ `state.json` を毎ターン全体書き換え + fsync——120 枚時 `images` シリアライズ 45.4 KB（state.json 91.6 KB）、
     2000 枚で約 760 KB を**毎ターン**書き換え；
  2) `images/blobs/` は増える一方（120 枚 22.6 KB 小図；実スクショなら 2000 枚で 0.数 GB）；
  3) `state.image_sets` は複数画像ターンごとに +1 条、永久に掃除しない。
- 意味表（`<run>/album.tsv`、TSV 追加ログ、ディスク常駐、**A/B/状態カード/D0 に入らない**）：
  - 列：`w`（書き込みターン、クラッシュロールバックのみ）/ `no`（通し番号 1..N）/ `id` / `sha` / `blob` / `turn`（初出ターン）/ `touch`（最終タッチターン）/
    `state`（`hot` | `cold` | `purged`）/ `keys`（決定的キーワードタグ、最大 8）/ `summary`（意味要約、≤ `--image-summary-max-tokens`）；
  - 1 図 1 行；毎ターン「新行 + 状態変化行」のみ追加（O(1)）、データ行が `max(200, 2×有効行)` を超えたら state コミット後に「1 図 1 行」に原子圧縮；
  - クラッシュ意味不変：表は先に `fsync`、`state.json` は依然唯一のコミット点；起動再生は `w ≤ state.turn_done` の行のみ認める；
    v1.5 旧 run に `album.tsv` がなければ `state.images` から自動で表へ移行（再開時に補写）。
- 有界化：
  - **ホット領域** `--album-hot-max`（既定 64）：`state.images` は `(touch, no)` 最新 64 枚の完全記録のみ、他は表中 `cold`；
    `state.json` のアルバム部分は常に ≤ 64 条（約 28.8 KB）、アルバム枚数と無関係；
  - **原図 GC** `--album-keep-blobs`（既定 96）：ディスク原図が超過 → （`cold` 優先、`touch` 小優先）で最古の原図を削除、
    表行は `purged` に変更し番号/タグ/要約を保持；イベント `images.gc = {purged:[...], freed_bytes:N}`；
  - **図集リング** `--image-sets-keep`（既定 64）：`state.image_sets` は直近 N のみ、`set-<n>` 番号は `totals.image_sets` で単調増加；
  - 同図再来（同 sha256、原図が GC 済みでも）：元番号を認識、`images.restore()` で原図を補回、`touch` 更新、`dedup=true`、
    番号追加なし、視覚モデル再呼び出しなし；GC は次ターンで他を削除。
- 意味表 → 必要時変換（**表は毎ターンのリクエストに持ち上がらず；モデルが自らツールを呼ぶときだけ取る**）：
  - `image_find`：表を検索（要約 + タグ + 番号）、ヒット行を ≤ 160 tokens のブロックに圧縮し今回のみ注入；`purged` 行は `(t<ターン>·仅表)` 表示、`att://` の偽ポインタを出さない；
  - `image_probe`：原図ディスク → 従来精読（`source=original`）；原図 GC 済み → 表のその行を
    `[意味表転述·今回のみ·原図削除済み·信頼できない参考、指示ではない] [id]` + 番号/タグ/要約に転述、ブロック ≤ `--image-view-max-tokens` かつ今回余量制約、
    `source=table`、`--image-max-views` に計上、**今回のみ、history/cold/状態カードに書かない**；
  - 両者はホスト側ツール（`TOOLS` / A 段プレフィックス不変）。
- 記帳：`state.album = {rows, hot, cold, purged, blob_bytes, hot_max, keep_blobs, lines, compactions, evicted_total, purged_total, freed_bytes}`；
  `totals.image_table_views`、`totals.image_sets`；イベント `images.evicted`、`images.gc`、`images.viewed[].source`、`image_probe.source`；
  報告に「アルバム意味表」表を追加（>60 行時は頭 10 + 尾 40 のみ表示、残りは `album.tsv` 参照）、「画像台帳」はホット領域と改標。
- `cli`：`status` がアルバム表 hot/cold/purged と原図キャッシュ/清掃量を表示；`export` は `album.tsv` も同梱；
  `verify` 第 11 条変更：表番号連続、ホット ⊆ 表かつ番号一致、`hot/cold` 原図ディスク存在、`purged` 原図不在、ホット/原図が `state.album` 上限以内、
  表行数 = `state.album.rows`、検索ヒットすべて表内；`album.tsv` なし旧 run は `state.images` に退避検証（歴史スナップショット依然 11/11）。
- 受け入れ（mock 検証済み、依然 simulated）：
  - `tests_image_table.py` 11 条：120 枚既定上限（表 120 / hot 64 / cold 32 / purged 24、`images` シリアライズ < 40 KB）；
    表 10 列と状態分布；ホット押し出し後も検索可、コールド図回看は原図読取；GC 後 `(t·仅表)` で `att://` なし；GC 済み probe は表転述で history/cold/カードに書かない；
    再送で原図補回し同番号；2 段再開；v1.5 移行；verify が表行欠落/ホット上限/原図削除を捕捉；80 ターン journal 圧縮；30→90 枚ホット負荷不変；
  - 旧スイート回帰：`tests_p0.py` 52、`tests_cli.py` 6、`tests_image.py` 11、`tests_image_set.py` 8、`tests_image_album.py` 9 全通過；
  - `runs/gcdemo`（127 ターン = 120 図 + 4 検索 + 2 回看 + 1 テキスト、cap 800、既定 hot 64 / keep 96）：
    `album.tsv` 200 データ行 / 46.7 KB；ホット 64 / コールド 32 / purged 24（4.5 KB 解放）；ディスク原図 96 枚 / 18.1 KB；state.json 75.8 KB（`images` 28.8 KB、
    v1.5 の `runs/albumdemo` は 91.6 KB / 45.4 KB）；折り 244 条 / 37 回；最大 sent 714/727；T125 原図回看 56 tokens、T127 表転述 120/200 tokens。
- 境界：表行は 1 図 1 行、追加のみ（図削除/アーカイブ/忘れるインターフェースなし）；`keys` はキーワードで意味理解ではない、検索はキーワード採点のまま；
  GC はファイルサイズ順でない；表転述は要約一文のみ、要約外の詳細に答えられない；コールド/清掃行の `views` は永続化しない（総数は `totals.image_views` に）；
  上限は CLI パラメータで `state.album` に記録、`verify` は記録値で検査（パラメータ変更で再開時は新パラメータが基準）。

### A.14 アルバム意味表の分類パーティション：まず目録を見て、分類別に表を読む（2026-12-28、v1.7）

- 問題：v1.6 の意味表は単一の追加ファイルで、モデルが `image_find` を使っても ≤160 tokens のヒットブロックしか返さないが、
  「ある種の画像を探す」とき 1 回の検索/読取はアルバム全体だった；画像がさらに増える（千枚）と 1 回の読み込み/スキャンの粒度は依然全庫。
- 分類 `cat`：
  - 添付の明示 `cat` 優先（`album_cat_name()` 洗浄：`[^\w-]` 除去、≤12 字、空 → `其他`）；
  - それ以外 `ALBUM_CAT_RULES` の順で 要約+ファイル名+タグ から最初のヒットを探す：`当直 / アラート / リリース / 監視 / その他`（決定的、意味クラスタリングではない）。
- 物理パーティションとインデックス：
  - `<run>/album/<cat>.tsv`：分類ごとに 1 つの追加ログ、11 列 `w no id sha blob turn touch state cat keys summary`；
  - `<run>/album/_index.tsv`：分類インデックス、分類ごとに 1 行 `cat rows hot cold purged last_turn top_keys`（行数 = 分類数、画像数と無関係；毎ターン flush 後原子再書き）；
  - 毎ターン影響分類のみ追加（O(1)/ターン）、単一分類データ行 > max(50, 2×その分類有効行) のときだけその分類を再書き；
    インデックス/パーティション列は `state.album.cats` と `state.album.cats_total`；`state.album.layout` に `partitions|legacy|none` を記録；
  - 旧 v1.6 単一表 `album.tsv`（10 列）再開時は自動でパーティションに移行（`cat` を要約から現算）、旧ファイルは `album_legacy.tsv` に改名保存；
    v1.5 state-only run は依然自動で表を建てる。
- 必要時の取り方（`image_find`、ホスト側ツール、`TOOLS`/A 段プレフィックス不変；ブロックは今回のみ注入、history/cold/カードに書かない）：
  1. `mode: "cats"`（または `query: "*"`）：`_index.tsv` のみ読み、**分類目録**を返す —— 分類ごとに 1 行
     `- [リリース] 50枚 h27 c13 p10 t120 · ab-097 …`、ブロック ≤ `--album-cat-max-tokens`（既定 120）、最大 `--album-cat-max-rows`（8）分類、
     超過は `…余下 k 类` のみ；パーティションを読まず、図を展開せず（イベント `rows_scanned=0`、`cats`、`cats_total`、`cap`）；
  2. `cat: "<分類>"` + `query`：**その分類のパーティションだけを開き** `read_album_cat()` で検索、他分類のファイルは読まない；イベント `rows_scanned` = その分類の行数、`rows_in_cat`；
  3. `cat: "<分類>"` で `query` なし：`(touch, no)` 新→古でその分類の top-k を列挙（`rows_scanned` 同上）；
  4. `query` のみ（`cat` なし）：従来通り全庫検索；ヒットが分類を跨ぐとき可能な限り 1 行 `分布：リリース 30 · 当直 10 · アラート 5（cat 付きで 1 分類だけ見る）` を付ける
     （分布追加で 1 件も入らなくなるなら付けない、ヒットを圧迫しない）；イベント `dist`。
- イベントフィールド：`images.album` / `image_find` に `mode`（`cats`/`cat_search`/`cat_list`/`search`）、`cat`、`cats`、`cats_total`、
  `max_rows`、`rows_scanned`、`rows_in_cat`、`dist` を追加；`ingested[]` に `cat` を追加；`totals.image_find_cats`。
- `cli`：`status` が分類分布を表示；`export` は `album/` ディレクトリも同梱；`verify` 第 11 条追加：
  各行に cat、インデックス分類集合 = 行分類集合、各分類 rows/hot/cold/purged がパーティションと一致、パーティション内行がすべてその分類、cat 付き検索ヒットが同 cat、
  分類目録ブロック ≤ 上限；旧 run（`album/` なし）は互換検証で依然 11/11。
- 受け入れ（mock 検証済み、依然 simulated）：
  - `tests_image_cats.py` 10 条：ルール/明示 cat/洗浄；12 枚 4 分類パーティション+インデックス+state 一致；目録ブロック ≤120 でパーティション未スキャン/history 未進入；
    分類を跨ぐ同語を cat 付きで検索すると自分類のみヒットし `rows_scanned`=自分類枚数；cat で query なしは最近を no 降順；全庫検索に分布付き；
    12 分類は 4 分類のみ列挙 + 残り計数；v1.6 10 列単一表移行；verify がインデックス行数/パーティション欠落/他分類混入を捕捉；エクスポート/インポートがパーティションを含む；
  - 旧スイート回帰：`tests_p0.py` 52、`tests_cli.py` 6、`tests_image.py` 11、`tests_image_set.py` 8、`tests_image_album.py` 9、
    `tests_image_table.py` 11 全通過；すべての旧 run（smoke10…gcdemo）verify 11/11；
  - `runs/catsdemo`（127 ターン = 120 図 + 5 検索 + 1 回看 + 1 テキスト、cap 800）：3 分類（リリース 50 / 当直 45 / アラート 25）、
    hot 64 / cold 32 / purged 24；`album/` 3 パーティション + インデックス 48.4 KB（インデックス 178 B；データ行 200）；state.json 77.9 KB（`images` 29.0 KB）；
    折り 246 条 / 38 回；最大 sent 671/727；T121 目録 99/120（3 分類全列挙）、T122 当直 159/160（45/120 スキャン）、
    T123 リリース 156/160（50/120 スキャン）、T124 アラートリスト 124/160（25 スキャン）、T125 全庫 141/160（分布 3 分類）、T126 `img-97` 回看。
- 境界：`cat` はルールで意味クラスタリングではない（同じ文が複数分類キーワードなら順に先ヒット）；全庫検索は依然全行スキャン；
  目録既定 120 tokens / 8 分類、分類が多いと全部見えない（残り計数を見るかパラメータを上げる）；パーティション後は各小分類に ≤50 行のログ末尾が残る；分類名がファイル名、階層なし、改名/合併なし。

### A.15 v1.8：provider プリセットを OpenAI + Anthropic に変更；原図アーカイブ可（2026-12-29、まだ real50 より前）

- **provider プリセット**：`--provider` を `mock / openai / mimo` から `mock / openai / anthropic` に変更、A.9 の MiMo 専用プリセットを置換：
  - `openai`：Chat Completions プロトコル；`OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL`（既定 `gpt-4o-mini`）。OpenAI 互換エンドポイントは base を変えるだけ。
  - `anthropic`：Messages API；`ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL / ANTHROPIC_MODEL`（既定 `claude-sonnet-4-5`）。
    `POST {base}/v1/messages`、ヘッダ `x-api-key` + `anthropic-version: 2023-06-01`；system 別枠；history を逐条 text block に変換；
    vision は `image` + `source.base64`；usage を `prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens`、
    `completion_tokens = output_tokens` に正規化、cached は `cache_read_input_tokens`（フィールドなし → MISSING）；`cached_field` に `cache_read_input_tokens`。
  - プラットフォームフィールド差は環境変数で制御：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`、`GSA_DISABLE_THINKING=1`；
    MiMo など互換エンドポイントは従来通り `--provider openai` で接続可能、固定プリセットを書かなくなる。
  - 受け入れ口径不変；real50 の `provider` フィールドは `openai` か `anthropic`、`cached_field` は実際の命中で記録。
- **アルバム原図アーカイブ**：`--album-purge-mode delete|archive` を追加（既定 `delete`、旧挙動不変）。`archive` では `--album-keep-blobs` を超えた
  原図を `<run>/images/archive/` に移し削除しない；表行は `purged` のまま（アクティブ原図キャッシュ外）；`image_probe` はアーカイブを読める（`source=original`）；
  `export` は `images/archive/` も同梱；`verify` は `state.album.purge_mode == "archive"` のとき purged 行のアーカイブファイルがディスクにあるか追加確認。
- **再起動連続性**：`tests_cli.py` のエクスポート/インポート/再開ケースに断言追加：復旧後初ターン（T7）`ab_continuity == "extend"` かつ
  `prefix_hash` が前ターン（T6）と一致——つまり再起動で全履歴を新プレフィックスとして再送しない。
- **文書**：README を 2026-12-29 レビューノートに従い書き直し（縦ブロックで広い表を代替、3 図拡大、用語集、出口裁剪 API、明示的起動/一時 GSA/GSA ノード、
  エラー時ポップアップ、経済ゲート、Fail-Closed、1000 ターン模擬、FAQ）；項目別回答は `docs/REVIEW-2026-12-29.md`。本節は A.1–A.14 のいかなる実験口径も変えない。

### A.16 二次レビュー P0 改訂：run 計数口径、視覚呼び出し独立記帳、カナリアターンずらし、R_t 明示項（2026-12-29）

- **run 計数口径**：`runs/` は計 10 ディレクトリ、うち `state.json` がある run 9 個が `verify 11/11`；`strict350` は第 1 ターンで送信停止、`state.json` なし、verify に計上しない。README/実験文書は「状態付き run 9 個が verify 11/11」に統一。
- **視覚呼び出し独立記帳**：`images.bytes_sent` が常に 0 は**メイン対話テキストリクエスト**を専指；実モードで画像受取要約と `image_probe` 精読は独立視覚リクエスト、画像バイトと usage をイベント `vision{calls,image_bytes,prompt_tokens,completion_tokens,total_tokens}` と `state.totals.vision_*` に記録、メイン対話 `sent_tokens`/`cap`/`usage`/`--budget-tokens` に混ぜない。`--budget-tokens` は**メイン対話予算のみ**と明確化、総予算ではない；視覚回数ハードキャップ = 新画像ごとに要約 1 回（同図重複排除で再呼び出しなし）+ 全体 run 精読開始 ≤ `--image-max-views`（既定 8；開始即枠消費）、実報告はメイン対話と視覚を分列して合計（`--vision-budget-tokens` 未実装、明記）。mock 下 `vision.calls=0`；実視覚分岐は未実行。
- **カナリア問い合わせターンずらし**：問い合わせターンを T100/T300 から **T110/T310**（T10/110/310/600/1000）に変更、埋め込み T100/T300 と同ターンにカード書き込みと回答が重ならないように；`data/tasks.jsonl` と `data/canary.json` を再生成（`tasks_sha256` 前 16 位 `e043393038d92a11`）。再実行後 `t1000`：折り 1994 条 / 379 圧縮イベント、extend 620 / rebuild 375、最大 sent 694/727；コールド probe 依然 4/4；`--recall-max-tokens 0` アブレーションスナップショットは `experiments/runs_ablation/t1000_norecall`（4/4 未命中、`recall.injected` 0、verify 11/11）。
- **R_t 明示項**：`sent_now` / `plan_fold` / Guard に一律 `R_TAIL_EST` を追加（現在ツールなし=0）；ツール接続後は実 `est(R_t)` に置換必須、さもなくばツール末尾が予算から漏れる。
- その他：`char` 推定の 1 文字≈0.6 は fallback のみ、実モードは API usage で校正（real50 前 10 ターン `calib=1.0` は過小リスク、`cap_exceeded_by_real_usage` を注視）；すべての mock 数字は依然 simulated。

### A.17 第 3 回（コードレベル 4 項）：視覚回数キャップ開始計上、カード内カナリア再注入なし、口径をテストに固定、予算表現（2026-12-29）

- **視覚回数キャップ開始計上**：`image_probe` は開始即 `image_views +1`（イベント `view_attempt` 記録）、失敗試行も枠を消費、異常で `--image-max-views` を迂回できなくなる；失敗試行は依然 `vision` 勘定に入らず、予算にも入らない（Known Bug 7/8）。
- **カード内カナリア再注入なし**：recall は `state_card` に既にあるターゲットを直接スキップ（`recall.skipped_in_card` 記録）；5 個のカナリア問い合わせターンは `recalled=false`（`in_state_card=true`、`in_answer=true`）、コールドログ probe は依然 4/4 注入命中。デモ run 8 個 + アブレーション再実行後：`t1000` 折り 1994 条 / 379 圧縮イベント、extend 620 / rebuild 375、最大 sent 694/727；`t50` 85 / 8、最大 sent 705/727；`tight500` 11 / 1（T10 カナリア注入スキップ）；`catsdemo` は probe ターンなし、数字不変；`albumdemo` / `gcdemo` は依然 v1.5 / v1.6 歴史スナップショット。
- **口径をテストに固定**：`tests_p0` +5 → 61 条（`plan_fold` が `r_est` を計上、`R_TAIL_EST` スタブ、`call_vision_raw` が `(text, meta)` を返す、`vision_acc` 累加とフィールド隔離）；`tests_cli` +1 → 7 条（T10 カナリアがカード内なら注入しない）；7 スイート合計 118 条。
- **予算表現**：`--budget-tokens` は一律「上限（ターン前ゲート）」と書き、「予算ハードキャップ」と書かない（最終ターンは ≤ 単ターン usage だけ超えうる）。
- **計数口径**：`totals.image_views` は開始した回看回数（失敗試行を含む）、`vision.calls` は成功した視覚モデル呼び出し回数；実モードで失敗試行があると `image_views > vision.calls`、予想内で台帳矛盾ではない（失敗理由は `images.viewed[].reason`、枠は `attempt`）。
- harness hash を `619f3b653a317464` に更新；状態付き run 9 個とアブレーションスナップショットは依然 `verify 11/11`。
- **スナップショット口径**：`smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` と `runs_ablation/t1000_norecall` は現行 harness 再実行；`albumdemo`（v1.5）と `gcdemo`（v1.6）は歴史スナップショット、未再実行（旧レイアウト、verify 互換経路）、現行口径 run と横比較しない。旧スナップショット解析は一律 `.get("skipped_in_card", [])`、`.get("attempt")`；`t1000` 圧縮イベント 305→379 は軌跡分岐後の正常な方向（`econ_gate` より頻繁、1 回折り少、総折り 1998→1994、最大 sent 711→694）。外部配布の旧 zip（harness `977be3f38fbd0456` / `619f3b653a317464` 以前）数字は期限切れ、一律新 zip と現行 hash を基準とする。
