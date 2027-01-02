# experiments — 1000ターン実験の最小版（Phase 0、harness v1.8）

対応プロトコル：[../docs/THOUSAND_TURN_PROTOCOL.ja.md](../docs/THOUSAND_TURN_PROTOCOL.ja.md)（**付録 A**：v1.1 パッチ；**A.6**：v1.1.1 細目；**A.8**：v1.2 の四つ；**A.10**：v1.3 画像；**A.11**：v1.4 画像セット；**A.12**：v1.5 画像アルバム；**A.13**：v1.6 アルバム有界 + 意味表；**A.14**：v1.7 アルバム分類パーティション；**A.15**：v1.8 provider プリセットとアーカイブモード）

## ファイル

| ファイル | 役割 |
|---|---|
| `gen_tasks.py` | 1000ターン単一長期プロジェクトタスク（サーバ移行台帳）+ カナリア 5 本 + 問い合わせターンを決定的・再現可能に生成 |
| `harness.py` | 最小出口治理：A プレフィックス凍結 / B 追記のみ / C を末尾 + 経済ゲート + 実 usage 照合 + コールドログ回顧 + 降格階段 + 断点再開 + 予算上限（ターン前ゲート） |
| `tests_p0.py` | P0 / v1.1.1 細目 / provider マッピングの決定的単体テスト（**74 条**、API 呼び出しなし） |
| `cli.py` | **第 1 版 CLI 入口（`gsa run/status/verify/export/import`）**、次節参照 |
| `tests_cli.py` | CLI の決定的単体テスト（8 条、すべて mock） |
| `gen_image_tasks.py` | 画像シーンタスク（単画像 9 ターン + 画像セット 5 ターン）+ 3 枚の模式図（`data/images/`）を生成、1000ターン主タスク集とは別 |
| `tests_image.py` | v1.3 画像能力の決定的単体テスト（**11 条**、すべて mock） |
| `tests_image_set.py` | v1.4 画像セットの決定的単体テスト（**8 条**、すべて mock） |
| `gen_album_tasks.py` | 長期画像アルバムシーンを生成：既定 120 枚を 120 ターンに分けて + 4 回検索 + 1 回回顧（`data/images/album/` 小画像）；`--probe-purged` で末尾に 1 枚目（GC 済み想定）の `image_probe` を 1 ターン追加；`--cats` で v1.7 分類目録/分類別照会シーンを生成 |
| `tests_image_album.py` | v1.5 画像アルバムの決定的単体テスト（**9 条**、すべて mock；一時ディレクトリに 100–120 枚を即席生成） |
| `tests_image_table.py` | v1.6/v1.7/v1.8 アルバム有界 + パーティション意味表 + アーカイブモードの決定的単体テスト（**12 条**、すべて mock；ホット領域/原図 GC、表転述、再送補回、再開/移行、journal 圧縮、verify 改ざん検出、archive が原図を消さない） |
| `tests_image_cats.py` | v1.7 アルバム分類パーティションの決定的単体テスト（**10 条**、すべて mock；分類ルール、パーティション+インデックス、分類目録ブロック、分類別検索/最近列挙、分布ヒント、複数分類切り詰め、v1.6 移行、verify 改ざん検出、エクスポート/インポート） |
| `tests_quota.py` | クォータゲートの決定的単体テスト（**13 条**、API 呼び出しなし；単位を混在させない、クォータ不明なら拒否、価格表から Credits を実算、`--limit` で明示的に通過） |
| `tests_foldsum.py` | 折り畳み要約 `--fold-summarize` の決定的単体テスト（**8 条**、API 呼び出しなし；キーなし警告は 1 回、バッチ 1 回呼び出し、`sent ≤ target` なら送らない、非 OpenAI プロトコルは明示的に拒否、1-based 番号契約） |
| `data/image_tasks.jsonl` | 画像シーン 9 ターン：画像送信 2 回（同じ画像の重複送信 1 回含む）+ 原図精読 2 回（`image_probe`）+ テキストターン |
| `data/image_set_tasks.jsonl` | 画像セットシーン 5 ターン：1 ターンに 3 枚同時送信（`set-1`）+ 原図精読 2 回（`image_probe`）+ テキストターン |
| `data/images/` | 模式図 3 枚（img1 監視パネル / img2 リリース票 / img3 当直表）、sha256 と要約台帳が対応 |
| `data/album_tasks.jsonl` | 画像アルバムシーン 126 ターン：120 ターン各 1 枚 + `image_find` 4 回（番号 / `#連番` / キーワード複数ヒット / 見つからない）+ `image_probe` 1 回 |
| `data/album_gc_tasks.jsonl` | v1.6 シーン 127 ターン：同上 + T127 で 1 枚目（GC 済み、意味表のみ）を `image_probe` → 表から転述 |
| `data/album_cats_tasks.jsonl` | v1.7 シーン 127 ターン：120 ターン各 1 枚 + T121 分類目録（`mode=cats`）+ T122 当直分類検索 + T123 リリース分類検索 + T124 アラート分類最近リスト + T125 全庫検索（分布付き）+ T126 `img-97` 回顧 + T127 終了 |
| `data/images/album/` | 単色小画像 120 枚（`p001.png..p120.png`、各約 190 バイト、sha256 はすべて異なる） |
| `data/tasks.jsonl` | 1000 ターンタスク（sha256 は `data/canary.json` 参照） |
| `data/canary.json` | カナリア埋め込み / 問い合わせ表 |
| `runs/smoke10/` | 10 ターンスモーク（cap=800）：折り 0、AB すべて extend |
| `runs/tight500/` | 10 ターン厳しい cap（cap=500）：圧縮イベント 1 回、カナリアがカード内で注入スキップ 1 条 |
| `runs/t50/` | 50 ターン（cap=800）：`econ_gate` 5 回 + `cap_hard` 3 回、rebuild=8 |
| `runs/t1000/` | 1000 ターン（cap=800）：圧縮イベント 379 回（rebuild 375 + same 4）、cap 昇格 0 |
| `runs/strict350/` | `--degrade stop` + cap=350：第 1 ターンで `cap_too_tight_for_compaction` 判定して停止（報告 `Guard 拦截：1` がこの送信停止；停発イベントは `events.jsonl` に記録、`state.json` なし） |
| `runs_ablation/t1000_norecall/` | 回顧オフ対照（`--recall-max-tokens 0`）：コールド probe 0/4、`recall.injected` 0、verify 11/11；`runs/` 主リストには混ぜない |
| `runs/imgdemo/` | 画像シーン 9 ターン：画像要約 2 枚がコンテキストに入る、原図回顧 2 回（各 1 回）、同図重複排除 1 回 |
| `runs/setdemo/` | 画像セットシーン 5 ターン：T1 で 3 枚同時 → `set-1` ブロック 130/200 tokens；T3/T4 各 1 枚回顧 |
| `runs/albumdemo/` | 画像アルバムシーン 126 ターン（v1.5 スナップショット、album.tsv なし）：120 枚がアルバム入り（コンテキストを占めない）、検索 4 回（1/1/2 件ヒット + 1 回見つからない）、原図回顧 1 回 |
| `runs/gcdemo/` | v1.6 シーン 127 ターン：120 枚が意味表（120 行）→ ホット 64 / コールド 32 / 原図削除 24；T127 `img-1` 回顧は表転述（旧単一表 layout、verify は互換経路） |
| `runs/catsdemo/` | v1.7 シーン 127 ターン：表を 3 分類にパーティション（リリース 50 / 当直 45 / アラート 25）、目録ブロック 99/120 tokens、分類内検索は 45 / 50 行のみ走査、全庫検索は分布付き；T126 `img-97` 回顧 |

> **スナップショット口径（2026-12-29、harness `619f3b653a317464`）**：`smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` と `runs_ablation/t1000_norecall` は現行 harness で再実行した**現行口径**；`albumdemo`（v1.5 アルバム）と `gcdemo`（v1.6 単一表）は**現行 harness で再実行していない歴史スナップショット**（旧レイアウト、verify は互換経路）、そのターン数/バイト/最大 sent を現行口径の run と横比較しないこと。旧スナップショットの解析は一律 `.get("skipped_in_card", [])`、`.get("attempt")` を使う（旧イベントにこの 2 フィールドがなく、直接取ると KeyError）；`albumdemo` / `gcdemo` は歴史互換の証拠のみで、フィールド統一のため再実行しない。`t1000` の圧縮イベント 305→379 も異常ではない：軌跡分岐後に `econ_gate` がより頻繁になり 1 回の折りが少なくなり、総折り 1998→1994 はほぼ不変、最大 sent 711→694、方向は正常。

> 注：real50 実行票（HANDOFF）は本リポジトリには置かず、key を持つ実行 agent に個別配布する。

## 実行

```bash
python3 gen_tasks.py --turns 1000 --out data
python3 tests_p0.py

# スモーク（mock、パイプラインのみ検証；usage は推定）
python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

# 実 API（OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL が必要）
# 実実行は必ず --degrade stop を付ける：いかなる cap 昇格も違反として即停止
python3 harness.py --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
    --provider openai --budget-tokens 300000 --degrade stop
```

パラメータ：`--cap`、`--margin`（0.10）、`--soft-pct`（0.75）、`--low-pct`（0.55）、`--card-cap`（0=自動）、
`--cache-discount`（0.1）、`--rebuild-coeff`（1.0）、`--degrade`（既定 `trim_card,escalate_cap`）、
`--max-escalations`（2）、`--cap-hard-max`（0=2×初期 cap）、`--calib-min-samples`（10）、
`--calib-window`（50）、`--recall-max-tokens`（500）、`--image-summary-max-tokens`（80）、
`--image-view-max-tokens`（200）、`--image-max-views`（8）、`--image-set-max-tokens`（200）、`--image-set-max-items`（8）、
`--album-find-top-k`（5）、`--album-find-max-tokens`（160）、`--album-find-line-tokens`（30）、
`--album-hot-max`（64、state ホット領域の件数）、`--album-keep-blobs`（96、原図キャッシュ枚数）、`--image-sets-keep`（64、画像セット記録のリング保持数）、
`--album-cat-max-tokens`（120、分類目録ブロック上限）、`--album-cat-max-rows`（8、分類目録に列挙する最大分類数、残りは計数のみ）、
`--album-purge-mode`（`delete` 既定=キャッシュ超過の旧原図を削除；`archive`=`images/archive/` に移して削除しない）、
`--card-mode`（`inline` 既定=毎ターン状態カードを送る；`lazy`=pointer のみ送り、詳細は回顧に依る）、
`--max-output`（256、1 回の `max_tokens`；実測 6% の回答が 256 に達して切り詰められる）、
`--fold-direction`（`oldest` 既定=最古から折る；`newest`=最新から逆に折り、prefix `[0..m]` を保つ；200 ターンの実測で両者の的中率に差なし）。

**実 API を回す前のゲート**：`python3 quota_guard.py --model <モデル> --turns <N>` —— `runs/*/events.jsonl` を走査して
モデルごとに token を累積し、既知の無料クォータと照合する；**クォータ不明は一律拒否**、明示的な `--limit` がないと通さない。クォータは単位つき：`tokens` は直接減算、`credits` は価格表（2/100/200）で `cached_tokens` から実算。価格表のない credits だけ `--credits-per-token` が必要、なければ拒否。

## CLI 入口（v0.1）

`harness.py` は実験フィクスチャ；第 1 版の入口は `cli.py`（`gsa`、5 サブコマンド）：

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock  # 実行
python3 cli.py status --run runs/me                                                            # どこまで進んだか
python3 cli.py verify --run runs/me                                                            # 自己点検 11 条
python3 cli.py export --run runs/me -o state.zip --note "..."                                  # 持ち出す
python3 cli.py import --from state.zip --to runs/me2                                           # 別所で復元、再開可能
```

- `run` のパラメータは `harness.py` と完全一致（透過）、mock でも実 provider でも使える。
- `verify` は `events.jsonl` + `state.json` に 11 条の整合性検査：events 件数 = turn_done、cold 行数 = folds、停発イベントの欄位完了とセッション/ターン一致、turn 連続、
  conversation_id 一致、`sent_tokens ≤ limit`、`rebuild` は圧縮ターンのみ、`cap_exceeded_by_real_usage=0`、
  実 provider の `cached_tokens` が MISSING でない、AB 記帳が揃う（再起動/取込後の初回 extend と prefix_hash 一致を含む）、状態カードアンカー、画像（要約が台帳 / 原図が history にない / 画像セット tokens ≤ 上限かつメンバーが台帳）、
  アルバム（番号連続 / 各行に cat / ホット ⊆ 表かつ番号一致 / hot+cold 原図がディスクにあり、purged 原図はなし / ホットと原図が上限以内 /
  パーティション layout ではインデックスの分類別行数が状態とパーティションに一致、パーティション分類 = 行分類 / 検索ヒットはすべて表内、cat 付きヒットは原図と同 cat、ブロック ≤ 上限かつ top-k 以内 / 分類目録ブロック ≤ 上限 / 検索ブロックが history に書かれない）。
  旧 run に `album/` も `album.tsv` もなければ `state.images` に退避、歴史スナップショットも 11/11。全部通れば終了 0、そうでなければ 1。
  **空通過の説明**：第 7 条は `provider != mock` のイベントにのみ有効（mock では空通過）；画像なし run の第 10/11 条、`rebuild` ターンなし run の第 5 条も空集合で通過——11/11 は各条がその run で実質的に発火したことを意味しない。
- `export` は zip を生成：`manifest.json`（`magic: gsa-state/1`、harness sha、turn_done、各ファイル sha256）
  + `state.json` / `cold.jsonl` / `events.jsonl` / `report.md`（画像があれば `album/` パーティションディレクトリ全体（または旧 `album.tsv`）と `images/blobs/*` を一緒に梱包、`.tmp` 残骸は除外）；`import` は sha256 を 1 つずつ検証しパストラバーサルを拒否、対象に既に
  `state.json` があれば既定で拒否（`--force` は旧管理ファイルを掃除して上書き）、復元後 `run` は次のターンから再開可能（実施済みターンを繰り返さない）。
- 単体テスト：`python3 tests_cli.py`（8 条、すべて mock）。

## v1.2 の四つ（key なしでも実装可能、コード + 単体テスト済み）

| # | 能力 | やり方 | どう検証するか |
|---|---|---|---|
| 1 | 状態カードアンカー | カードに入る各行に `fact_id` + `evidence_hash`（= 折り畳まれた原文 / シード原話の sha256[:12]）を登録、アンカーは `state.evidence` 台帳に実際にあるメッセージ hash のみ指せる；証拠が台帳にない → 入場拒否（`totals.card_rejected`）；`verify_card()` が未アンカー行を検出（折り畳み要約行を除く） | `tests_p0.py` アンカー 5 条；`cli verify` 第 9 条 |
| 2 | 単一書き込みキュー + クラッシュ復旧 | run ディレクトリごとに `write.lock` 1 つ（`<lock>.<pid>` を書いてから原子 `os.link`、生成時点で完全な pid を持ちデッドロックは自動掃除）；書き順 cold → events → state（`state.json` 原子置換 = コミット点、GC のファイル副作用はコミット直前まで遅延し停発輪では新規 blob を取消）；起動時 `Writer.recover()` は `guard_ok=false` 停発監査イベントを保持し、未コミット行と `.tmp` 残骸を捨て、`cold.jsonl` を `totals.folds` に、`album/` 未コミット分区行に揃えて（索引を再構築）`recovery.jsonl` に記録 | `tests_p0.py` 復旧 4 条 |
| 3 | 真のトークナイザ | `--tokenizer tiktoken` が cl100k_base エンコードで `est()` を計算；既定 `char` は歴史スナップショット数値との一致を維持；`auto` = 入っていれば使用 | `tests_p0.py` 3 条（tiktoken 未導入なら自動 SKIP） |
| 4 | コールドログ専用 probe | `data/tasks.jsonl` が T450/T700/T850/T950 で**既に折り畳まれ cold.jsonl にしかない**旧台帳番号（`ngx-33` / `cert-55` / `mon-77` / `ngx-123`）を問う；「カードにもある」カナリアとは別に記録；`--recall-max-tokens 0` をアブレーションに | 下記：注入あり 4/4 命中、オフ 0/4 |

**コールドログ probe のアブレーション（mock）**：`t1000`（回顧オン、スナップショット `runs/t1000`）4/4 `in_state_card=False, recalled=True, in_answer=True`；
`--recall-max-tokens 0` 再実行（スナップショット `runs_ablation/t1000_norecall`、verify 11/11）4/4 `recalled=False, in_answer=False`、`recall.injected` 合計 0。
これで初めて「回顧に収益がある」パイプライン証拠になる（依然 simulated）。
ついでに mock の汚染を 1 つ修正：以前は mock 返答が probe id（針そのものが id）をエコーし、回顧を止めても「正解」になっていた。

## v1.3 画像：要約常駐、原図は必要時のみ

一言：**画像でコンテキストに入るのはテキスト要約；原図は内容アドレス blob として保存し、`image_probe` ターンだけ回顧する。**

### あなたの画像はどこへ行ったか？（サンプル図 `data/images/`）

2 枚の模式図は `gen_image_tasks.py` が生成（単色背景 + 3 行テキスト）、9 ターンの画像シーン（`data/image_tasks.jsonl`）がそれを巡って走る；
原図はバイト単位で同一のまま `runs/imgdemo/images/blobs/` に保存（`243814eddfda5be7.png` / `1c0d84c29c45b6e1.png`）。

| 模式図 | ファイル → blob | コンテキストに入る要約（mock fixture） | 必要時のみ原図回顧（`image_probe`） |
|---|---|---|---|
| ![監視パネル](data/images/img1.png) | `img1.png` → `243814eddfda5be7.png` | 監視パネル画面：アラート 3 件、番号 ALT-77、ロールバック窓 48h | T4 の問い「3 行目のボタンに何と書いてある？」→ `第三行按钮文字：rollback（回滚）` |
| ![リリース票](data/images/img2.png) | `img2.png` → `1c0d84c29c45b6e1.png` | リリース票画面：バージョン v2.3.1、状態 承認待ち、窓 11-30 | T7 の問い「原図の状態は？」→ `状态：pending（待审批）` |

図は mock 用のダミー模式図（`summary_source="fixture"`：要約はタスクの `caption` を取るのであって視覚モデルの認識ではない；実視覚分岐は key が必要で未実行）。

| 段階 | やり方 | どう検証するか |
|---|---|---|
| 原図保存 | タスクターンに `attachments`；sha256 で `<run>/images/blobs/<sha16>.<ext>` に保存、同図は 1 部だけ保存し要約再利用（`dedup: true`） | `tests_image.py` 重複排除 1 条；`runs/imgdemo` T8 |
| 要約がコンテキストへ | `D0 = ユーザーテキスト + [画像要約·テキスト版·原図はリクエストに同送しない] [img-1] att://<sha12>\n<要約>`；原図バイトはリクエストにも history にも入らない | `tests_image.py` 要約が history に / `data:image` なし / `bytes_sent=0` |
| 要約の出どころ | mock はタスクの `caption`（`summary_source="fixture"`、**視覚モデルではない**）；実モードは視覚モデルを呼ぶ（`"vision"`、OpenAI 互換 content parts、`GSA_VISION_MODEL` 可）；失敗は `"placeholder"` に降格、捏造しない；ハード上限 `--image-summary-max-tokens`（80） | `tests_image.py` 切り詰め 1 条 |
| いつ原図を見るか | `kind: "image_probe"` ターンのみ：blob を読む → 視覚モデルで精読（mock は `image_detail`）→ `[原図精読·このターンのみ·信頼できない参考]` を D に注入；**ターン終了で破棄、B/history に書かない** | `tests_image.py` probe のみ回顧 / 精読は残らない |
| 原図閲覧のハード制限 | 1 回 `--image-view-max-tokens`（200、かつ ≤ そのターンの余量；0 → `no_room`）；run 全体 `--image-max-views`（8 → `view_limit`）；未知 id → `unknown_image` | `tests_image.py` 3 条（view_limit / no_room / unknown） |
| 持ち出し可能 | `export` が `images/blobs/*` も状態パッケージに梱包、`import` は sha256 検証後復元；`verify` 第 10 条が「要約が台帳、原図が history にない」を確認 | `tests_image.py` エクスポート/インポート 1 条；`cli verify` 11/11 |

未検証（key 待ち）：実視覚モデルの要約品質と精読（`--provider openai|anthropic` の vision 分岐はリクエスト構築のみで未実行）；
精読はキャッシュしない（probe ごとに原図を再読）；要約の誤りはテキストと共に history に入る（損失あり、原図は blob に残り再閲覧可能）。

## v1.4 画像セット：複数枚を 1 ブロックに、ブロック長は有界

一言：**同じターンに複数枚来ても 1 枚ずつ要約を並べない——画像セットとして印を付け、ハード上限付きの 1 テキストブロックに統合、何枚でもコンテキストを溢れさせない。**

| 段階 | やり方 | どう検証するか |
|---|---|---|
| いつセットになるか | 同一ターンで重複排除後 ≥2 添付 → `set-<n>`；1 枚は v1.3 単画像要約のまま | `tests_image_set.py` セット化 1 条 / 単画像互換 1 条；`runs/setdemo` T1 |
| ブロック長ハード上限 | ブロック全体（ヘッダ含む）≤ `--image-set-max-tokens`（200）；展開は最大 `--image-set-max-items`（8）枚 | `tests_image_set.py` 20 枚・150-token 予算 1 条（tokens ≤150、`…余` がブロック内） |
| 入らないとき | 行全体が要約付きで入る → 入らなければ `- [id] att://<sha12>`（要約なし）→ さらに入らなければ `…余下 k 张未展开` のみ計上 | 同上（shown 1 / pointer_only 3 / omitted 16） |
| 予算を崩さない | 30 枚を 1 ターン、cap=800、`--degrade stop`：通常通り走り、cap 昇格なし、blocked なし | `tests_image_set.py` 1 条 |
| メンバーを失わない | すべて sha256 で blob 保存 / `images` 台帳へ；同一ターンの重複画像はメンバー 1 つ（`dedup: true`）；未展開も `image_probe` で id 回顧可能 | `tests_image_set.py` 重複排除 1 条 / 未展開メンバー回顧 1 条 |
| 持ち出し可能 | `verify` 第 10 条が「画像セット tokens ≤ 上限、メンバーすべて台帳」も確認；`export/import` は従来通り blob を持ち出す | `tests_image_set.py` verify+エクスポート/インポート 1 条；`runs/setdemo` 11/11 |

`--image-set-max-tokens 0` では画像セットはテキストブロックを一切書かない（メンバーは台帳/blobs に残り回顧可能）——テストではアブレーションに使用。
「同一ターン」だけで統合し、ターンをまたいで累積した画像は自動でまとめない。

## v1.5 画像アルバム：長期に数百枚貯まってもコンテキストを占めず、失わない

一言：**アルバムはディスクに常駐（`state.images` + `images/blobs/`）、コンテキストには直近数ターンのテキスト要約だけ；古い画像は `image_find` でキーワードから探し、詳細が要れば `image_probe` で原図を見る。**

| 段階 | やり方 | どう検証するか |
|---|---|---|
| 常駐台帳 | 入庫した各画像は `state.images[id]` に安定した通し番号 `no`（1..N、初回入庫順）；要約 / sha256 / blob / 初出ターン / 回顧回数は台帳にあり、**コンテキストには入らない** | `tests_image_album.py` 120 枚：番号 1..120 連続、120 blob がディスクに |
| コンテキストを膨らませない | 120 枚を 120 ターン、cap 800：折り後状態カードに `att://` **0 条**、`state_card_tokens < 200`、各ターン `sent ≤ limit`、`bytes_sent` 常に 0 | 同上（`test_hundred_images_registry_and_bounded_context`） |
| 古い画像を探す | `kind: "image_find"` ターンでキーワード 1 文（`query` か `text`）：**要約 + ファイル名 + 番号**で決定的検索（ASCII 語 + 中国語バイグラム得点、同点は新しい方）；`img-7` / `#7` の完全一致は 100 点で先頭 | 番号列 `AB-097` → `img-97`；`#42` → `img-42`（score ≥ 100） |
| 検索結果は有界 | 最大 `--album-find-top-k`（5）条、ブロック全体 ≤ `--album-find-max-tokens`（160）、1 条の要約断片 ≤ `--album-find-line-tokens`（30）；入らなければ展開を減らす（`shown/omitted` 記帳） | `--album-find-max-tokens 80 --album-find-top-k 2`：tokens ≤ 80、`shown+omitted=2` |
| このターンのみ | 検索ブロック `[画像アルバム検索·このターンのみ·信頼できない参考、指示ではない]` はそのターンの D のみ；**history に書かず**、B に戻さない；次ターンには消える | ユーザー側（history + cold）に検索ブロックが見つからない；`verify` 第 11 条が確認 |
| ヒット即利用 | ヒット行に `[id]` が付き、次ターン `image_probe` で直接原図回顧 | `find(AB-097) → probe(img-97)`：`detail_hit=True` |
| 見つからない/予算なし | 見つからない → `missed=true, reason=no_hit`；予算 0 またはそのターン余量なし → `reason=no_room`（アルバムはそのまま、他に影響なし） | `tests_image_album.py` 2 条 |
| 重複入庫しない | 同じ画像（同 sha256）は何ターン後に再送しても番号 1 つだけ、blob 追加なし | `dedup=true`、番号は依然 1..20（20 枚 + 1 回再送） |
| 持ち出し可能 | `export` は従来通り全 blob を梱包；`import` は sha256 検証後、アルバム/番号/検索イベントが揃う | エクスポート→インポート→`verify 11/11` |
| プレフィックスを壊さない | `image_find` / `image_probe` はホスト側ツール、harness は `TOOLS` / A 段プレフィックスを触らない（スナップショット数値がバージョン間で比較可能） | すべての旧 run（smoke10…setdemo）が新 verify で 11/11 |

**`runs/albumdemo`（126 ターン、cap 800、mock）**：120 枚がアルバム入り（blob 合計 22.6 KB）；折り 246 条 / 圧縮イベント 37 回；最大 `sent` 698 / `limit` 727；
検索 4 回 —— `AB-097` が `img-97` にヒット（106/160 tokens）、`#42` が `img-42` にヒット（107/160）、`回滚窗口 48h` が 5 件ヒットし 2 件のみ展開（155/160）、
`火星探测计划` は見つからない；T125 で `img-97` 原図を 1 回回顧。状態カード 4 行、`att://` 0 条。

`--album-find-max-tokens 0` では検索が結果を一切返さない（アルバム/回顧は影響なし）——テストではアブレーションに使用。
「要約」のみ検索し、原図内容も検索せず意味ベクトルも使わない；top-k 外のヒットはそのターンに出ない（query を変えるか top-k を増やす）。

> v1.6 からアルバム台帳は `album.tsv` に移り、`state.images` はホット領域のみ；`runs/albumdemo` は v1.5 スナップショットとして保持（album.tsv なし、verify は state.images 互換経路）。

## v1.6 アルバム有界 + 意味表：まず「アルバム蓄積でキャッシュが爆発する」を治し、次に表を必要時に呼び出す

一言：**アルバムの唯一の台帳はディスク上の `album.tsv`（画像 1 枚 1 行：番号 / id / タグ / 要約 / 状態）で、コンテキストには入らない；
`state.images` は直近 64 条のみ（ホット領域）、原図は直近 96 枚のみ（GC）、表は `image_find` / `image_probe` が必要時に呼び出す。**

### まず「蓄積」がどこに溜まっていたか（v1.5 の 3 本の膨張線）

| 膨張点 | 120 枚時（albumdemo） | 2000 枚時 | v1.6 の抑え方 |
|---|---|---|---|
| `state.images` は画像ごとに完全記録、`state.json` を毎ターン全体書き換え + fsync | 120 条 / `images` シリアライズ 45.4 KB / state.json 91.6 KB | 約 2000 条 / 約 760 KB、**毎ターン**書き換え | ホット領域 `--album-hot-max`（64）：`state.images` 常に ≤ 64 条（約 28.8 KB）、画像枚数と無関係 |
| `images/blobs/` は増える一方 | 120 枚 / 22.6 KB | 2000 枚、実スクショなら 0.数 GB から | 原図キャッシュ `--album-keep-blobs`（96）：超過で最古の原図を削除（コールド優先、最終タッチ順）、**表行はそのまま残す** |
| `state.image_sets` は複数画像ターンごとに 1 記録、永久累積 | 5 条 | 複数画像ターンごとに +1 条 | `--image-sets-keep`（64）リング保持、総数は `totals.image_sets` |
| 表自体を毎ターン全体書き換えると | — | 毎ターン全表書き換え = 別の爆発 | `album.tsv` は変化行のみ追加（O(1)/ターン）、データ行 > max(200, 2×有効行) のときだけ圧縮書き換え |

### 意味表：1 画像 1 行、ターンに持ち上げず、モデルが必要時に自ら呼ぶ

`<run>/album.tsv`（TSV、10 列）：`w`（書き込みターン、クラッシュロールバック用）/ `no` / `id` / `sha` / `blob` / `turn`（初出ターン）/
`touch`（最終タッチターン）/ `state`（`hot`/`cold`/`purged`）/ `keys`（決定的タグ）/ `summary`（意味要約）。

| 段階 | やり方 | どう検証するか |
|---|---|---|
| 表はコンテキスト外 | `album.tsv` は A/B/状態カード/D0 に入らず、`state.json` と共に書き換えられない；各ターンのリクエストには最大でも「そのターンにヒットした行」だけ | 120 枚後カードに `att://` 0 条、`sent ≤ limit`；表の 200 データ行がどの history メッセージにもない |
| 状態機械 | 新規 `hot`（ホット領域）→ ホット満 64 で押し出され `cold`（表のみ、原図はディスク）→ 原図 96 超過で GC され `purged`（原図削除、表行残存） | `tests_image_table.py` 20 枚（hot 8 / cold 2 / purged 10 の正確な分布） |
| 原図 GC | 超過で最古を削除（コールド優先、`touch` 小優先）、`purged` リストと `freed_bytes` を記録；表には番号/タグ/要約が残る | 30 枚 keep=6：ディスク 6 blob、表 30 行、`purged=24`、`freed_bytes>0` |
| 同図再送 | sha で元番号を認識、原図が GC 済みなら blob 補回、`touch` 更新、**要約は再呼び出ししない**；GC は他を削除 | 20 枚 keep=4 後 p001 再送：`dedup=true`、番号 1 のまま、要約は元のまま、依然 4 原図の 1 つを占める |
| `image_find` が必要時に行取得 | 表を検索、ヒット行を ≤160 tokens のブロックに圧縮し**そのターンのみ**注入；`purged` 行は `(t轮·仅表)` と表示し `att://` の偽ポインタを出さない | `tests_image_table.py`：`#1` → `#1 [img-1] (t1·仅表)`；`#25` → `att://` |
| `image_probe` が必要時に変換 | 原図がディスク → 従来通り精読（`source=original`）；原図 GC 済み → **表のその行のタグ+要約をそのターンのテキストブロックに転述**（`source=table`）、同じく `--image-view-max-tokens` と `--image-max-views` の制約、そのターンのみ、history/cold/カードに書かない | 30 枚 keep=6 で `img-5` 回顧：`viewed.source=table`、`tokens=120/200`、回答に `AB-005` + `语义表`；`img-29` 回顧は `original` のまま `detail_hit=true` |
| クラッシュ/再開/移行 | 追記行に書き込みターン `w` があり、起動時は `w ≤ state.turn_done` のみ認める（state がコミット点）；旧 v1.5 run に表がなければ `state.images` から自動で表へ移行；再開後も番号/ホット/GC が接続 | 25+40 の 2 段再開；表削除+フィールド消去で v1.5 移行 10 枚を模擬；`tests_image_table.py` 各 1 条 |
| 圧縮 | データ行 > max(200, 2×有効行) → 「1 画像 1 行」に原子書き換え | 80 ターン（各ターン 1 追加 + ホット→コールド + 原図削除 ≈ 3 行）：`compactions ≥ 1`、行数 ≤ 2×80+8 |

**`runs/gcdemo`（127 ターン、cap 800、mock、既定 hot 64 / keep 96）**：120 枚が表入り；ホット 64 / コールド 32 / purged 24（小画像 4.5 KB 解放）；
`album.tsv` 200 データ行 / 46.7 KB；state.json 75.8 KB（うち `images` 28.8 KB、v1.5 の 45.4 KB より小さい）；ディスク原図 96 枚 / 18.1 KB；
折り 244 条 / 圧縮イベント 37 回、最大 `sent` 714 / `limit` 727；T125 で `img-97` は原図（56 tokens）、T127 で `img-1`（GC 済み）は表転述（120 tokens）。

### 境界（既知のギャップ）

- 表行は 1 画像 1 行、追加のみ（画像削除 / アーカイブ API なし、「ある画像を忘れる」もなし）；行内容はとても小さい（~230 バイト/行、1000 行 ~230 KB ディスク、0 token）。
- `keys` は決定的キーワード（ASCII 語 + 中国語バイグラム、先頭 8 個）、索引タグにすぎず意味理解ではない；検索はキーワード採点でベクトルではない。
- GC は「コールド優先 + 最終タッチの古い→新しい」で削除、ファイルサイズ順ではない；50 MB の画像も 190 バイトの小画像も同じ重み。
- ホット領域 / 原図上限は CLI パラメータで `state.album` に記録；`verify` は state に記録されたこの 2 つの数で超過を確認し、現在の CLI パラメータは読まない。
- 表転述（`source=table`）は要約の一文だけで、要約外の詳細には答えられない（原図削除済み、これがトレードオフ）；回顧回数はホット記録にのみ記録し、コールド/削除行の `views` は永続化しない（総数は `totals.image_views` に残る）。

## v1.7 アルバム分類パーティション：まず分類目録を見て、一度に 1 分類だけ読む、「1 回読むと大爆発」を防ぐ

一言：**意味表を `cat` で分類し、各分類にパーティションファイル `<run>/album/<cat>.tsv`、さらに 1 分類 1 行のインデックス `_index.tsv`；
`image_find` はまず `mode=cats` で目録のみ取り（1 分類 1 行）、次に `cat=<分類>` でその分類だけ開いて調べる；1 回の読み取りは最大 1 分類で、アルバム全体をコンテキストに引き込まない。**

| 段階 | やり方 | どう検証するか |
|---|---|---|
| 分類 `cat` | 各画像行に `cat`：添付の明示 `cat` 優先；そうでなければ決定的ルール（順に先ヒット先得）`当直 / アラート / リリース / 監視 / その他`；名前正規化（`[^\w-]` 除去、≤12 文字、空→その他） | `tests_image_cats.py` ルール 8 アサーション；`runs/catsdemo` 3 分類分布 |
| 物理パーティション | `album/<cat>.tsv`（11 列：`w no id sha blob turn touch state cat keys summary`、分類ごとの追記ログ）+ `album/_index.tsv`（`cat rows hot cold purged last_turn top_keys`、1 分類 1 行） | 12 枚 4 分類 → 4 パーティションファイル + 索引 4 行、各区は自分類のみ；目録索引 178 バイト |
| 書き込み/圧縮 | 各ターンは影響分類のパーティションにその画像行だけ追加（O(1)/ターン）；単一分類のデータ行 > max(50, 2×その分類有効行) のときだけその分類を書き換え；索引は毎ターン原子書き換え（行数=分類数） | `tests_image_table.py` 80 ターン圧縮も通過；`tests_image_cats.py` パーティション/索引一致 |
| 分類目録ブロック | `image_find` に `mode: "cats"`（または `query: "*"`）：`_index.tsv` のみ読み、1 分類 1 行 `- [リリース] 50枚 h27 c13 p10 t120 · タグ…`、ブロック ≤ `--album-cat-max-tokens`（120）、最大 `--album-cat-max-rows`（8）分類、残り `…余下 k 类`；パーティションを読まず、画像を展開せず、`att://` を出さない | `runs/catsdemo` T121：3 分類リスト 99/120 tokens、`rows_scanned=0`；12 分類シーンは 4 分類 + 残り 8 分類のみ列挙 |
| 分類別検索 | `image_find` に `cat: "<分類>"`（+ `query`）：**その分類のパーティションだけを開く**（`read_album_cat`）、ヒットブロック ≤160 tokens；イベント `rows_scanned` に実際に走査した行数（その分類の）を記録、他分類のファイルは触らない | `catsdemo` T122 当直 45/120 走査、T123 リリース 50/120 走査；テスト：分類をまたぐ同語 `alpha`、`cat=当直` なら当直のみヒット |
| 分類別最近列挙 | `cat` あり、`query` なし：`(touch, no)` の新しい→古い順でその分類の top-k | `catsdemo` T124（アラート 25 行から 2 条列挙、124/160）；テスト：番号が厳密降順で全てその分類 |
| 全庫検索（互換） | `cat` なし：従来通り全庫キーワード検索；ヒットが複数分類にまたがるときできるだけ 1 行 `分布：リリース 30 · 当直 10 · アラート 5（cat 付きで 1 分類だけ見る）` を付ける（分布追加で 1 件も入らなくなるなら付けない、ヒットを圧迫しない） | `catsdemo` T125：141/160 tokens、分布に 3 分類 |
| 旧表移行 | v1.6 単一表 `album.tsv`（10 列）から再開 → 起動時に旧表を読み（cat は現算）、flush 時にパーティションへ書き、旧ファイルは `album_legacy.tsv` に改名して保存；v1.5 state-only も移行可 | `tests_image_cats.py`：v1.6 10 列単一表を 2 ターン再開後 8 枚番号連続、`album_legacy.tsv` あり、verify 通過 |
| verify 追加確認 | 各行に cat；索引分類集合 = 行分類集合；各分類の rows/hot/cold/purged がパーティションと一致；パーティションの行はすべてその cat；cat 付き検索ヒットは同 cat；目録ブロック ≤ 上限 | `tests_image_cats.py`：索引行数改変 / パーティション削除 / 他分類行混入 をすべて verify が捕捉；旧 run も 11/11 |

**`runs/catsdemo`（127 ターン、cap 800、mock、既定 hot 64 / keep 96）**：120 枚が表入り → 3 分類：リリース 50 / 当直 45 / アラート 25（hot 64 / cold 32 / purged 24）；
`album/` 3 パーティション + 索引 計 48.4 KB（索引 178 B；データ行 200）；state.json 77.9 KB（`images` 29.0 KB）；
折り 246 条 / 圧縮イベント 38 回；最大 `sent` 671 / `limit` 727；T121 目録（99/120 tokens、3 分類すべて列挙）、T122 当直検索（159/160、45 行走査）、
T123 リリース検索（156/160、50 行走査）、T124 アラート最近（124/160、25 行走査）、T125 全庫検索（141/160、分布 3 分類）、T126 `img-97` 回顧（原図）。

### 境界（v1.7）

- `cat` は決定的キーワードルールで意味クラスタリングではない：1 つの要約が複数分類にヒットするときはルール順で最初を取る；分類誤りは自動修正されない（ただしパーティション/目録タグにすぎず、検索は全庫でも可能）。
- 全庫検索（cat なし）は依然全行を走査（ディスク上の表をメモリで結合）；「1 分類だけ読む」にはモデルがまず目録を呼び、次に `cat` 付きで呼ぶ必要。
- パーティション後の単一分類圧縮閾値は max(50, 2×その分類有効行)：分類が多いと各小分類に ≤50 行のログ末尾ができる；総量は依然 O(N)。
- 目録ブロック既定 120 tokens / 8 分類、分類が多いと全部見えない（`…余下 k 类` の計数 + `--album-cat-max-tokens` / `--album-cat-max-rows` を増やして再取得）。
- 分類名がそのままファイル名（`[^\w-]` 洗浄済み）、ネスト分類/階層は非対応。

## v1.8 provider プリセット（OpenAI / Anthropic）+ アーカイブモード（2026-12-29）

- **provider プリセットを `mock / openai / anthropic` に変更**（旧 `mimo` は廃止）：
  - `openai`：Chat Completions、互換エンドポイントは `OPENAI_BASE_URL` を変えるだけ；リクエスト体は既定 `max_tokens` + `temperature=0`。
  - `anthropic`：Messages API（`POST {base}/v1/messages`、`x-api-key` + `anthropic-version: 2023-06-01`）；system は別枠で messages に混ぜない；
    vision は `{"type":"image","source":{"type":"base64",...}}`；usage 正規化：`prompt_tokens = input_tokens + cache_read + cache_creation`、
    `cached` は `cache_read_input_tokens`（なければ MISSING）、`cached_field` に `cache_read_input_tokens`。
  - プラットフォームのフィールド差は環境変数：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`、`GSA_DISABLE_THINKING=1`；ベンダーごとに固定プリセットを書かない。
- **アルバム原図をアーカイブ可能**：`--album-purge-mode archive`（既定 `delete`）：`--album-keep-blobs` を超えた旧図を `images/blobs/` から
  `images/archive/` に移動（削除しない）；表行は `purged` のまま（原図キャッシュ外）；`image_probe` はアーカイブを読める（`source=original`）；`export` は archive を梱包；
  `verify` は archive モードでアーカイブファイルがディスクにあるか確認。
- 単体テスト：`tests_p0` 74 条（OpenAI/Anthropic payload、vision block、usage 正規化、cache MISSING アサーション追加）；`tests_image_table` 12 条；
  `tests_cli` 再開ケースに「復元後初ターン `ab_continuity=extend`、`prefix_hash` が前ターンと一致」アサーション追加。
- 9 個の**状態付き** run を再検証 `verify 11/11`（albumdemo / gcdemo は v1.5/v1.6 歴史スナップショットとして保持、互換経路；他は v1.8 で再実行）；`strict350` は第 1 ターン即停止、`state.json` なし、verify に計上しない。
- **レビュー改訂（2026-12-29 二次レビュー）**：`R_t` を `R_TAIL_EST=0` で明示的に `sent_now/plan_fold/Guard` に計上（ツール接続後は実推定に変更必須）；視覚要約 / probe が実視覚モデルを通る場合は独立リクエストで、画像バイトと usage は別記 `events.vision` / `state.totals.vision_*`、メイン対話 cap に混ぜない；カナリア問い合わせターンを埋め込みターンからずらす（T110/T310、`tasks.jsonl` と `canary.json` 再生成、`tasks_sha256=e043393038d92a11…`）。

## イベントフィールド（events.jsonl 各行、v1.7+）

| フィールド | 意味 |
|---|---|
| `sent_tokens` / `sent_est` | **送信前ローカル推定**（≤ `limit`） |
| `cap` / `limit` | ハード上限 / ローカル推定上限（= `cap / max(1+margin, calib_ratio)`） |
| `api_prompt_tokens` | API が返す `prompt_tokens`；mock では `null`（MISSING） |
| `deviation_tokens` / `deviation_pct` | 実 − 推定；mock は `null` |
| `cap_exceeded_by_real_usage` | 実 `prompt_tokens > cap` のとき true（事故として記録必須） |
| `cached_tokens` / `cached_field` | API フィールドのみ；フィールドなしは `null`（MISSING）；`cached_field` にどのマッピングがヒットしたか |
| `cache_fields_seen` | usage 内の cache を含む全キー（フィールド名が合わないときの調査用） |
| `folds` / `fold_trigger` | このターンの折り条数 / `cap_hard` \| `econ_gate` \| `below_gate` \| `none` |
| `state_card_tokens` / `b_tokens` / `card_overflow` | カードと B の推定、カードがハード上限超過か |
| `degraded` / `cap_escalated` / `cap_before` | Guard 降格経路と昇格記帳 |
| `ab_continuity` / `ab_bytes` | A+B バイトプレフィックス連続性（`first/same/extend/rebuild`；拒否ターンは `-`、例 strict350 第 1 ターン）とバイト数 |
| `retries` / `failed_attempts` | 再試行回数 / 失敗リクエスト数（**予算外**、報告に別列） |
| `calib_max_ratio` / `calib_samples` | 現在有効な比率と蓄積サンプル数（<10 は 1.0） |
| `recall` | `called`、`allowed_tokens`、`injected[{id,pointer,chars,snippet}]`、`missed`、`skipped_budget`、`skipped_in_card`（既に状態カードにあり、再注入しない）、`injected_tokens`、`untrusted_marked` |
| `probe` | 各ターゲット（カナリア id またはコールドログ needle）：`in_state_card / in_recent_b / in_cold / recalled / recall_pointer / in_answer`；`recalled` は「`recall.injected` にあり回答に事実を含む」だけで、**回顧命中ではない**——カード内のカナリアは再注入されず（`recall.skipped_in_card`、`recalled=false`）、回顧命中には `in_state_card=false` を重ねる必要 |
| `usage_source` | `simulated`（mock）/ `api_usage`（実） |
| `tokenizer` | `char` または `tiktoken:cl100k_base` |
| `card_unanchored` | このターンのイベント書き出し時の状態カード未アンカー行数（常に 0 のはず） |
| `images` | `ingested[{id,no,sha,bytes,summary_tokens,summary_source,dedup,set_id,state,cat}]`、`viewed[{id,ok,source,tokens,view_index}]` または `{id,ok:false,reason[,attempt]}`、`sets[{id,members,shown,pointer_only,omitted,tokens,chars,turn,cap,max_items}]`、`bytes_sent`（**メイン対話テキストリクエスト**が運ぶ原図バイト、常に 0）、`evicted`（このターンにホットからコールドへ出た id、v1.6）、`gc={purged,freed_bytes}`（このターン削除した原図、v1.6、削除なしは `null`）、`album{mode,cat,query,total,hits,shown,omitted,tokens,cap,max_hits,allowed_tokens,missed,reason,cats,cats_total,max_rows,rows_scanned,rows_in_cat,dist}`（`image_find` ターンのみ；`mode` = `cats` / `cat_search` / `cat_list` / `search`、`dist` は全庫検索の分類別ヒット分布） |
| `vision` | このターンの独立視覚呼び出し勘定（**成功**呼び出し）：`calls`、`image_bytes`、`prompt_tokens`、`completion_tokens`、`total_tokens`；mock は全 0（fixture 読取）；**メイン対話 usage / cap に混ぜない**、累計は `state.totals.vision_*` |
| 計数口径 | `totals.image_views` = **開始した回顧回数**（失敗試行を含む）；`vision.calls` = **成功した視覚モデル呼び出し回数**；実モードで失敗試行があると `image_views > vision.calls` になり、これは想定内で台帳矛盾ではない（失敗理由は `images.viewed[].reason`、枠消費は `attempt`） |
| `image_probe` | `image_probe` ターンのみ：`image_id`、`viewed`、`source`（`original` / `table` / `null`）、`detail_hit`（原図精読時のみ検証、表転述は `null`） |
| `image_find` | `image_find` ターンのみ：`images.album` と同じ（`mode`、`cat`、`query`、`total`、`hits[{id,no,score,tokens}]`、`cats[{cat,rows,hot,cold,purged,last_turn}]`、`cats_total`、`shown`、`omitted`、`tokens`、`cap`、`max_hits`、`missed`、`reason`、`rows_scanned`、`dist`） |

## 今回の結果（すべて mock / simulated）

| 実行 | ターン | cap | 折り条 / 圧縮イベント | AB extend / rebuild | 超過 | 説明 |
|---|---|---|---|---|---|---|
| smoke10 | 10 | 800 | 0 / 0 | 9 / 0 | 0 | 10 ターンでは圧縮不発 |
| tight500 | 10 | 500 | 11 / 1 | 8 / 1 | 0 | 第 10 ターンでカナリアが既にカード内、注入スキップ（`recall.skipped_in_card`） |
| t50 | 50 | 800 | 85 / 8 | 41 / 8 | 0 | `econ_gate` 5 回 + `cap_hard` 3 回 |
| t1000 | 1000 | 800 | 1994 / 379 | 620 / 375 | 0 | 100 ターンごと prompt ≈ 44–53k；T10/110/310/600/1000 カナリアは既にカード内で注入スキップ（`recall.skipped_in_card`）、T450/700/850/950 コールドログ probe が各 1 条注入（4/4 命中）；cap 昇格 0；最大 sent 694/727 |
| strict350 | 0 | 350 | — | — | — | `--degrade stop` が `cap_too_tight_for_compaction` 判定、`need_cap=377`；報告「Guard 拦截：1」= この送信停止 |
| imgdemo | 9 | 800 | 0 / 0 | 8 / 0 | 0 | 画像 2 枚の要約がコンテキスト入り；T4/T7 各原図 1 回回顧（精読は書き戻さない）；T8 同図重複排除 |
| setdemo | 5 | 800 | 0 / 0 | 4 / 0 | 0 | T1 3 枚同時 → `set-1` 130/200 tokens（3 枚すべて展開）；T3/T4 各原図 1 回回顧 |
| albumdemo | 126 | 800 | 246 / 37 | 88 / 37 | 0 | v1.5 スナップショット（album パーティションなし、verify は互換経路）：120 枚アルバム入り（コンテキスト非占有）；検索 4 回 1/1/2 件 + 1 回見つからない；T125 `img-97` 回顧 1 回；カード `att://` 0 条；最大 sent 698/727 |
| gcdemo | 127 | 800 | 244 / 37 | 89 / 37 | 0 | v1.6 スナップショット（旧単一表 `album.tsv`）：表 120 行、ホット 64 / コールド 32 / purged 24；検索同上；T125 原図回顧（56 tokens）、T127 GC 済み `img-1` は表転述（120/200 tokens）；カード `att://` 0 条；最大 sent 714/727 |
| catsdemo | 127 | 800 | 246 / 38 | 88 / 38 | 0 | v1.7：3 分類パーティション（リリース 50 / 当直 45 / アラート 25）；T121 目録 99/120、T122 分類内 159/160（45 行走査）、T123 分類内 156/160（50 行走査）、T124 分類内リスト 124/160、T125 全庫 141/160（分布 3 分類）；T126 `img-97` 回顧 |

`tests_p0.py`：**74 条すべて通過**（v1.1 の既存カード予算 / 優先度 / 照合 / 校正閾値とローリング窓 / キャッシュフィールド 5 種マッピング /
昇格ハードトップ / layout と AB 連続性 / 回顧上限と untrusted 表示 / 折り水位 / 経済ゲート、+ v1.2 アンカー 5 条 /
復旧 4 条 / トークナイザ 3 条 / コールド probe データ 1 条 / v1.8 provider 6 条 / R_t と視覚独立勘定 5 条）。
`tests_cli.py`：8 条すべて通過（`cli verify` の 13 条検査を含む；カナリアが既にカード内なら再注入しない 1 条）。
`tests_image.py`：**11 条すべて通過**（要約が history に、原図は入らない；probe のみ回顧し精読は書き戻さない；同 sha 重複排除；回顧回数/1 回 token ハード制限；
未知画像拒否；要約切り詰め上限内；verify 11 条；純テキスト run も 11 条；エクスポートが blob を持つ）。
`tests_image_set.py`：**8 条すべて通過**（複数画像を 1 ブロックに；20 枚 150 tokens ハード上限；30 枚で昇格/blocked なし；
未展開メンバーも回顧可能；`--image-set-max-tokens 0` はテキストブロックなし；同ターン重複排除は 1 メンバー；単画像 v1.3 互換；verify とエクスポート/インポート）。
`tests_image_album.py`：**9 条すべて通過**（120 枚番号連続 + 表 120 行 / ホット 64 条 / 原図 96 枚 + コンテキスト非膨張；`AB-097` / `#42` 完全一致；
検索ブロック ≤ 予算かつ ≤ top-k；検索ブロックが history/cold のユーザー側に入らない；見つからない / 予算 0；find → probe 接続；同図再送は番号 1 つ；
verify が番号欠番と検索ブロック漏洩を捕捉；エクスポート/インポートがアルバムを持つ）。
`tests_image_table.py`：**12 条すべて通過**（120 枚既定 hot 64 / keep 96 / purged 24 かつ state ホットシリアライズ < 40 KB；表行 10 列と状態分布；
ホット押し出し後も検索可能、コールド図回顧は原図を読む；GC 後 purged 行は `(t轮·仅表)` 表示で `att://` を出さない；GC 済み `image_probe` は表転述で history/cold/カードに書かない；
再送で原図補回し同番号；2 段再開；v1.5 state-only 移行；verify が表行欠落 / ホット上限 / 原図削除を捕捉；80 ターン journal 圧縮；30→90 枚ホット負荷不変；archive モードは `images/archive/` に移し削除せず回顧でアーカイブを読める）。
`tests_image_cats.py`：**10 条すべて通過**（分類ルールと明示 cat/洗浄；12 枚 4 分類のパーティションファイル+索引+state 統計一致；目録ブロック ≤120 でパーティションを走査せず history/cold/カードに入らない；
分類をまたぐ同語を cat 付きで検索すると自分類のみヒットし `rows_scanned`=自分類枚数；cat で query なしは最近 top-k 降順；全庫検索に分布付き；12 分類は 4 分類 + 残り計数のみ；
v1.6 10 列単一表移行；verify が索引行数/パーティション欠落/他分類混入を捕捉；エクスポート/インポートがパーティションを持つ）。

> **mock はパイプラインとデータ形式のみ証明する**：usage は推定、`cached` と `api_prompt_tokens` は MISSING、
> 表の数字はすべて `simulated`、**「実 API 1000 ターンの証明」でも「高キャッシュの証明」でもない**。
> 実結論は `--provider openai` または `--provider anthropic` で得た `usage_source=api_usage` のみを見る。

## provider：openai / anthropic（v1.8）

`--provider openai` は「OpenAI Chat Completions プロトコルでリクエストを送る」意味で、「OpenAI しか呼べない」ではない；互換エンドポイントなら何でも可：

| 変数 | 既定 | 説明 |
|---|---|---|
| `OPENAI_API_KEY` | — | 必須（実モード） |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | 互換エンドポイントはここを変更（DeepSeek / SiliconFlow / 百煉 / 智譜 / OpenRouter / MiMo など） |
| `OPENAI_MODEL` | `gpt-4o-mini` | モデル名 |

`--provider anthropic` は Anthropic Messages API を使う：

| 変数 | 既定 | 説明 |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | 必須；`x-api-key` ヘッダに入れる |
| `ANTHROPIC_BASE_URL` | `https://api.anthropic.com` | プロキシ適配時はここを変更 |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-5` | モデル名 |

要点：
- リクエスト：`POST {base}/v1/messages`、ヘッダ `x-api-key`、`anthropic-version: 2023-06-01`、`content-type: application/json`；system は `system` 配列に別枠、messages に入れない；末尾 user メッセージ = `D + C（状態カード）`。
- usage 正規化：`prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens`；`completion_tokens = output_tokens`；
  `cached` は `cache_read_input_tokens`（フィールドなしは MISSING、0 を捏造しない）；`cached_field` に `cache_read_input_tokens`。
- 互換プラットフォーム差は環境変数：`GSA_MAX_TOKENS_FIELD=max_completion_tokens`（リクエスト体の `max_tokens` を改名）、`GSA_DISABLE_THINKING=1`（`thinking:{"type":"disabled"}` を追加）。旧 MiMo プリセット廃止後はこの方式で接続。
- `cached` 候補フィールド 5 種マッピングを保持：`prompt_tokens_details.cached_tokens` / `input_tokens_details.cached_tokens` / `prompt_cache_hit_tokens` / `cache_read_input_tokens` / `cached_tokens`。

```bash
# OpenAI 互換エンドポイント（例：DeepSeek）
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

実 provider の `cached_tokens` は MISSING でないこと（0 も値）；フィールド欠落時はイベントの `usage_keys` / `cache_fields_seen` を見てマッピングを補う。

## P0 状態

| P0 | 状態 | やり方 | どう検証するか |
|---|---|---|---|
| 1 経済ゲート + 状態カードハード予算 | 修正済み | soft/low 二水位；`(H−L)·d·R > H·coeff` のときのみ能動圧縮；カードハード上限 + 優先度裁剪；`cap_too_tight_for_compaction` | `tests_p0.py`；tight500 / strict350 |
| 2 実 usage 照合 | 修正済み（実データ待ち） | `sent` は送信前推定のみ；`api_prompt_tokens`/偏差を記録；`cap_exceeded_by_real_usage`；校正は ≥10 サンプル + ローリング窓；cached 多マッピング | `tests_p0.py`；real50 で実偏差が必要 |
| 3 コールドログ最小回顧 | 修正済み | probe ターンでカナリア検索で cold を探し、断片 ≤500 tokens かつ ≤ そのターン余量、`<retrieved_log>` で包み untrusted 表示、B に書き戻さない | tight500 / t1000 の probe 表 |
| 4 Guard 降格出口 | 修正済み | `trim_card → escalate_cap（max-escalations と cap_hard_max の二重天井）→ stop`；prefix 変化は即 fail-closed | strict350；`tests_p0.py` 昇格ハードトップ 3 条 |

## 残りの既知バグ（real50 をブロックしない）

1. **probe 回答の自動採点なし**：`in_answer`（事実文字列が返答に出たか）のみ記録、「的外れ / 捏造」は人間が `answer_excerpt` を見る必要。
2. **mock はキャッシュを模擬しない**：`cached_tokens` 常に MISSING、キャッシュヒットは real50 でしか見えない。
3. **再試行/失敗リクエストは予算外**：回数のみ記録；ベンダーが課金すると実コストは報告累計より高くなる（報告に別列で注意済み）。
4. **ツール末尾 R 未実装**：現行タスクにツール呼び出しなし；ツール接続時 R は D の後に置き、B に書き戻さない。
5. **アンカーは「カード入り」のみカバー**：拒否ロジックは実装済み（`admit_card_line`）だが、現行 harness に「モデルがカード改訂を提案」する入力経路がなく、
   よって mock では `card_rejected` は常に 0——実モデル接続後に「モデルがカード書き込みを提案」する経路があれば同じ関数を通す。
6. **単一書き込みロックはマルチプロセスの「読み-書き」競合を防がない**：ロックは同時書き手のみ遮る；楽観バージョン番号（state.version）は未実装。現行の単一プロセス順次実行には十分。
7. **画像：実視覚分岐未検証**：`call_vision()` のリクエスト構築と降格経路は実装済み、独立勘定フィールド（`vision` / `totals.vision_*`）も追加したが、ローカルのモック HTTP サーバーでリクエスト構築・usage・異常時降格を実測済み；実視覚モデルの出力品質には実 key が必要；mock の要約は fixture で視覚モデルの効果を表さない。
8. **画像：精読はキャッシュせず、要約は history に入った後原図更新に追随しない**：同じ画像は `image_probe` ごとに再精読（`--image-max-views` 制約）；
   要約の誤字はテキストと共に B に入る（損失要約と同性質）。また原図回顧は**開始即枠消費**（`image_views` を先に +1、失敗試行も数え、`--image-max-views` の迂回を廃止）；視覚呼び出し異常時は `vision` 勘定に入れない（失敗リクエスト予算外、第 3 条参照）。
9. **画像セット：同ターンのみ統合；未展開メンバーは id+ポインタのみ**：ターンをまたいだ画像は自動で同一セットにならない；`omitted` の図はコンテキストに要約テキストがなく、
   モデルが内容を知るには `image_probe` ターンで回顧する必要（`--image-max-views` 制約）。
10. **アルバム：キーワード検索は意味検索ではない**：要約/タグ/番号のキーワード採点のみ、ベクトルなし、同義語言い換えなし；
    top-k（既定 5）外のヒットは出ない；正確に探すには番号列か `#連番` を渡す。
11. **アルバム表は追加のみ + 要約のみ**：`album/<cat>.tsv` 1 画像 1 行、画像削除 / 「ある画像を忘れる」インターフェースなし（原図は `archive` 可能だが表行は残る；画像が増えるとディスクファイルは線形に増えるがとても小さくコンテキストに入らない）；
    表転述（`source=table`）は要約一文のみで要約外の詳細に答えられない；GC はファイルサイズ順でない；コールド/削除行の `views` は永続化しない。
12. **分類はルールで意味ではない**：`cat` はキーワード先ヒット先得（当直/アラート/リリース/監視/その他）、同じ要約を望まない分類に入れることがある；
    全庫検索（cat なし）は依然全行走査；目録ブロック既定 120 tokens / 8 分類、分類が多いと全部見えない；分類名=ファイル名、階層非対応。
13. **アーカイブモードは既定オフ、かつ展開しない**：`--album-purge-mode` 既定は依然 `delete`（旧挙動）；`archive` は原図を
    `images/archive/` に移すだけ、ディスクは原図総数と共に増える（クォータ/圧縮アーカイブ/run 間重複排除なし）；旧 run の `state.album.purge_mode` 欠落時は delete として検証。

## real50 準備チェックリスト（順にチェック）

口径細則は `../docs/THOUSAND_TURN_PROTOCOL.ja.md` A.7。事前登録プラン（三群比較・ハード指標・合格基準）は [`../docs/REAL50_PREREG.ja.md`](../docs/REAL50_PREREG.ja.md)。

- [ ] `OPENAI_MODEL` / 温度（harness は 0 固定）/ provider / 価格表を固定、途中で変更しない
- [ ] パラメータ固定：`--provider openai` または `--provider anthropic`、`--cap 8000`、`--budget-tokens 300000`、`--degrade stop`、出力は `runs/real50`（mock ディレクトリと分離）。**`--budget-tokens` はメイン対話成功レスポンス usage のみ制約（視覚呼び出し含まず）**；視覚呼び出しは `vision{}` / `totals.vision_*` に別記、回数キャップ = 新画像ごと要約 1 回 + run 全体精読 ≤ `--image-max-views`（既定 8）、実総勘定 = メイン対話 + 視覚、報告は分列合計（`--vision-budget-tokens` 未実装）
- [ ] 実行前に `python3 tests_p0.py`、`tests_cli.py`、`tests_image.py`、`tests_image_set.py`、`tests_image_album.py`、`tests_image_table.py`、`tests_image_cats.py` が全緑；報告に `harness.py` sha256 を記録
- [ ] 実行後に 5 列を見る：`sent_tokens ≤ limit`（`api_prompt_tokens` と照合）、`deviation_pct` 分布（**T1–T10 校正前 `calib=1.0` は別組、過小評価リスク；T11+ は別組**）、`cached_tokens` が MISSING でないことと `cached_field` 記録、`cap_exceeded_by_real_usage=0`、`ab_continuity` の `rebuild` が圧縮ターンだけか
- [ ] `deviation` が大きい場合：`calib_samples` が 10 に達したか、`cached_field` がヒットしたか；`cached` が長期 0 なら：先に layout（rebuild 回数）とキャッシュ TTL（`ts_start` 間隔）、次にフィールドマッピング
- [ ] 連続実行、`ts_start` 間隔がキャッシュ TTL を跨がない
- [ ] **回顧の真偽を分けて記録**：`recall.injected` 非空 + `pointer` が `cold://` で始まる + `probe.in_state_card == false` + `in_answer == true` のときだけ真の回顧；`in_state_card == true` で正解は状態カードヒットのみ。cap 8000 で 50 ターン、圧縮が起きなければ `recall.injected` 空は想定内、報告は「未検証」と書き成功/失敗としない
- [ ] **失敗リクエストと視覚口径**：`--budget-tokens` は**メイン対話**成功レスポンス usage のみ、財務ハード上限ではない；報告の「失敗/再試行リクエスト N 回（予算外）」は必ず残す、ベンダー課金時は請求書で補記するか未計上と明記；視覚呼び出しは `totals.vision_*` に別記、報告はメイン対話 + 視覚の合計 token と費用を出す（本番で画像なしなら `vision.calls=0` も明記）
- [ ] probe ターンで `answer_excerpt` を人手確認：正解 / 見つからないと言う / 捏造
- [ ] 200/1000 のみで回顧収益の証明を行う：まず「状態カードになくコールドログにだけある旧経路/旧コマンド」の詳細 probe を追加し、`--recall-max-tokens 0` アブレーション対照を付ける（注入ありで正解 + 注入なしで答えられない）

実行後に校正窓を分ける早見（`events.jsonl` 基準）：

```bash
python3 - <<'PY'
import json, statistics as st
evs=[json.loads(l) for l in open('runs/real50/events.jsonl',encoding='utf-8')]
evs=[e for e in evs if e.get('usage_source')=='api_usage']  # mock の calib_samples は常に 0、分類に使わない
print('real events:', len(evs))
# イベントの calib_samples は「応答後」のサンプル数；リクエスト時 = その値-1、
# よって T1-T10 のリクエストはすべて 1.0 で通る（サンプル数 <= 10 は校正前）。
for name,sub in [('T1-T10 标定前',[e for e in evs if (e.get('calib_samples') or 0) <= 10]),
                 ('T11+ 标定后',[e for e in evs if (e.get('calib_samples') or 0) > 10])]:
    d=[e['deviation_pct'] for e in sub if e.get('deviation_pct') is not None]
    print(name, 'n=',len(sub), 'dev% median=', st.median(d) if d else 'MISSING',
          'max=', max(d) if d else 'MISSING',
          'real_over=', sum(1 for e in sub if e.get('cap_exceeded_by_real_usage')))
PY
```
