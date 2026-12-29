# general-super-agent

<p align="center">
  <a href="README.md">🇨🇳 简体中文</a> |
  <a href="README.zh-TW.md">🇨🇳 繁體中文（中国台湾）</a> |
  <a href="README.en.md">🇬🇧 English</a> |
  <a href="README.fr.md">🇫🇷 Français</a> |
  <a href="README.ja.md">🇯🇵 日本語</a> |
  <a href="README.ko.md">🇰🇷 한국어</a>
</p>

> **ひとつの会話を一生続ける：新しいウィンドウを開かない、連続性を失わない、API 出口は常に有界、キャッシュを壊さない。**

ローカル Agent 向けの**クロスホスト・セッションシェル + 出口ガバナンス層**。

対外的にはユーザーはひとつの継続セッションだけを見る。内部的には LLM API へ送る各リクエストがハードトリミング・予算予約・監査可能なプローブを通る。記憶は外置き、ホット／コールド二層、必要に応じて回査。状態とログはエクスポート・バックアップ・移行できる。

**主要構成**：**セッションシェル + 可搬状態 + 照合可能な出口 + 最小 Guard**；圧縮器はプラグイン可能（ホスト既定・外部実装・GSA 自前）。隣接実装と共存境界は [docs/RELATED_WORK.md](docs/RELATED_WORK.md)。

> **Status: Design Manifesto / WIP Placeholder.**
> 本リポジトリはアーキテクチャ収束中・MVP 前の段階で、実行可能な完成品はまだない。性能・コスト削減・キャッシュヒット率・記憶精度の数値は一切主張しない。
> 将来の指標はすべて実 API `usage`・生ログ・再現スクリプトから取得する。数値の捏造、都合のいい窓の選択、モデル口径の混在、ログの手編集はしない。

> 本ファイルは**要約版**。完全版は [README.md](README.md)（中国語）と [README.en.md](README.en.md)（英語）を参照。`docs/` 配下の文書は中国語のみ。

---

## 1. なぜ必要か

長時間対話の Agent は最終的に 4 つの壁にぶつかる：

1. **コンテキストの線形膨張**：毎ターン履歴を再送するので、第 N ターンは N−1 ターン分を運び、累計は O(N²)。窓を大きくしても衝突が遅れるだけで、曲線は変わらない。
2. **動的コンテンツによるプレフィックスキャッシュの破壊**：キャッシュはバイト単位で同一のプレフィックスを要求する。System Prompt にタイムスタンプ・ターン番号・気分・現在状態を混ぜるか、状態カードを system に入れると、毎ターン プレフィックスが変わり Prefix/KV Cache が無効化され、バックエンドは満額で再計算する。
3. **記憶は汚れるか失われるか**：要約すると重要パス／ID／戻りコードが最初に消える。検索で取り戻そうとすると、検索結果がターンごとにコンテキストへ流れ込み、新しいゴミになる。さらに悪いことに、モデルは存在しないパスや番号を自信満々に作る。
4. **爆発を避けるために新しい窓を開き続ける**：ユーザーは引き継ぎ要約をコピーし、手動で新セッションを開くことを強いられ、「同じそれ」が消え、関係とプロジェクトの連続性が切れる。

> 外に対しては、ひとつの会話を最後まで；
> 内に対しては、毎リクエストに境界を；
> 記憶は外置き、必要に応じて回査；
> キャッシュ・状態・失敗経路はすべて監査可能。

---

## 2. コアアーキテクチャ（一目）

```text
[A 固定プレフィックス] System Prompt + ツール表（バイト固定、プレフィックスキャッシュを保護）
[B 確定済み履歴]       完了ターン/run の合法メッセージ列（追記のみ）
[D_N 現在の入力]       現在のユーザー入力
[C_N 当ターン動的]     状態カード / 要約索引 / 検索断片（揮発、末尾に配置）
[R_t 現在のツール]     assistant(tool_call) ↔ tool(tool_result)（現在 run 内で保持）
```

- **A**：バイト固定。変更は明示的なプレフィックス切替のみ（新しい `prefix_manifest_hash`）。
- **B**：追記のみ。削除・編集なし。圧縮時のみ一度だけ明示的再構築を許し、結果は状態カードへ折り込む。
- **D_N**：当ターンの入力（画像要約を含む）。
- **C_N**：状態カード・回査／検索断片・画像セット塊。当ターンのみ、B へは書かない。D の後ろに置くので、次ターンに消しても A+B+D は連続。
- **R_t**：現在 run のツール呼び出しと結果。run 内で追記のみ・ペア必須。現在はスタブ（`R_TAIL_EST = 0`）。

不変条件（完全版は契約 §2.2）：

- `prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version)`；いずれかが変われば新しいプレフィックスキー。
- C は D の後、R も D の後、tool_call / tool_result はペアで追記のみ。
- キャッシュ有効境界は D（および A/B の追記分）までと正直に宣言し、「全系列ヒット」とは言わない。
- ターン終了時のアーカイブ：非圧縮なら D をそのまま B へ追加し C は破棄；圧縮時は状態カード／要約とアーカイブ範囲宣言を 1 イベントとしてコミットし、再構築コストを別計上。

### いつ圧縮するか：計算してから、ではなく「計算する」

```text
sent > limit                                 → cap_hard    （必ず圧縮）
sent >= soft かつ (H−L)·d·R_remaining > H·coeff → econ_gate   （割に合う時だけ）
それ以外                                      → below_gate  （圧縮しない）
```

- `limit = cap / max(1 + margin, calib.max_ratio)`（`margin` 既定 0.10）；`soft = 0.75·limit`、`low = 0.55·limit`。
- 圧縮は A+B プレフィックスを変えるので旧キャッシュは無効になり、次回は満額再構築。だから「圧縮で節約できるキャッシュ料 × 残りターン数 > 再構築 1 回分のコスト」のときだけ主体的に圧縮する。
- 一度トリガーされたら一気に `low`（または B が空）まで。`cap_hard` が毎ターン発火するなら設定が実行不能（`cap_too_tight_for_compaction`）と判定して停止し、空回りしない。
- 状態カードの上限は `min(cap·0.35, 圧縮可能空間 / 2)`、下限 80 tokens；カナリアは絶対に削らない。

### 予算の口径

`--budget-tokens` は**メイン会話の予算**（メイン会話の成功レスポンス usage のみ加算、ビジョン呼び出しは含まない）。ビジョン呼び出しは `vision{}` / `totals.vision_*` に別計上し、回数ハードキャップ（新規画像ごとに要約 1 回、同一画像は重複呼び出しなし；run 全体で原画像の精読 ≤ `--image-max-views`、既定 8；**開始時点で枠を消費**）。実際の総計 = メイン会話 + ビジョン。レポートは必ず分けて記載し合計を出す。`--budget-tokens` は**ターン前ゲート**（送信前に累計 `prompt+completion` を見て到達なら停止）であり、最後の 1 ターンで最大 1 ターン分だけ超過しうる。トークン単位の厳密なハードキャップではない。

---

## 3. 五つの原則

1. **単一セッション永続**：対外的に `conversation_id` はひとつ。圧縮・チェックポイントは内部で起き、新窓を強制しない。
2. **API 出口のハードトリミング**：`sent ≤ limit` はハード上限。`cap_hard` / `econ_gate` / Guard の三重ゲート。超えたら Fail-Closed で停止。
3. **記憶は外置き、モデルをハードディスクにしない**：ホット文脈／状態カード+要約／コールドログの三層。旧原文は `cold.jsonl`、ポインタで回査、断片は ≤ 500 tokens かつ当ターンのみ。
4. **自己証明ループを防ぐ**：送信前の推定 `sent_tokens` と、API が返す実 `usage`（`api_prompt_tokens` / `deviation_pct` / `cached_tokens`）を分けて記録。欠けたフィールドは `MISSING`（null）で、0 で埋めない。
5. **Fail-Closed には境界がある**：予算超過・プレフィックス不一致・設定不能 → 停止または明示的降級。黙って全履歴に戻ることは絶対にしない。

原則が衝突したときの優先順位は **Fail-Closed > ハード上限 > 連続性**。

---

## 4. 現在の証拠（すべて mock）

- 7 スイート **118 条**のユニットテストが全通過（`tests_p0` 61、`tests_cli` 7、`tests_image` 11、`tests_image_set` 8、`tests_image_album` 9、`tests_image_table` 12、`tests_image_cats` 10）。
- `runs/` は 10 ディレクトリ：**9 つの状態付き run が `cli verify` 11/11**；`strict350` は第 1 ターンで送信停止・`state.json` なし・verify 対象外。
- 回査オフのアブレーション `runs_ablation/t1000_norecall`（verify 11/11、メイン一覧には混ぜない）：コールドログ probe は注入あり 4/4、`--recall-max-tokens 0` で 0/4。
- `t1000`：折り込み 1994 条 / 圧縮イベント **379** 回、`extend` 620 / `rebuild` 375、最大 `sent` **694/727**。
- **すべて mock の数字**であり、実 API の証拠ではない。`cached_tokens` と `api_prompt_tokens` は一貫して `MISSING`。

---

## 5. 実行方法

```bash
cd experiments

python3 tests_p0.py

python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

python3 cli.py run    --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock
python3 cli.py status --run runs/me
python3 cli.py verify --run runs/me
python3 cli.py export --run runs/me -o state.zip --note "..."
python3 cli.py import --from state.zip --to runs/me2
```

実 API で走らせる場合（まだ未実行）：

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
  --provider openai --budget-tokens 300000 --degrade stop
```

---

## 6. 境界（正直な宣言）

- **実 API のデータは 0 件**。mock の数字はすべて `simulated` / `fixture` と明記し、実測と偽らない。
- **検索はキーワードであり意味検索ではない**（ベクトルなし、言い換えに弱い）。
- **画像は原画像を毎ターン送らない**（0 バイト）。要約は ≤ 80 tokens、アルバム表はコンテキストに入らない（0 tokens）。
- **`src/` は未着手**：アダプタ・バックグラウンド要約・サブエージェントはまだない。`R_t` はスタブ。
- **実ビジョン分岐は未検証**、`--vision-budget-tokens` は未実装。
- **脅威モデル**は自前のバグと誤設定のみ。悪意あるプラグインや対抗的攻撃は対象外。
- 目標ホストでの共存を実測するまで**互換性は主張しない**。
- 次は real50（50 ターン、実 API の usage を取得）。それまでは実 API の数字は存在しない。

---

## 7. ドキュメント

| 内容 | 場所 |
|---|---|
| 完全版 README（中国語） | [README.md](README.md) |
| 完全版 README（英語） | [README.en.md](README.en.md) |
| 出口レイアウト・不変条件・Fail-Closed の正式口径 | [docs/V1_CONTRACT.md](docs/V1_CONTRACT.md) |
| 千ターン実験の検証方法・各バージョンの変更（付録 A.1–A.17） | [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.md) |
| 実行可能な harness・単体テスト・デモ run・パラメータ | [experiments/](experiments/) |
| 隣接実装と共存境界 | [docs/RELATED_WORK.md](docs/RELATED_WORK.md) |

## License

MIT — [LICENSE](LICENSE) を参照。
