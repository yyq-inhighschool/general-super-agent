# experiments — minimal thousand-turn experiment (Phase 0, harness v1.8)

Corresponding protocol: [../docs/THOUSAND_TURN_PROTOCOL.md](../docs/THOUSAND_TURN_PROTOCOL.en.md) (including **Appendix A**: v1.1 patch; **A.6**: v1.1.1 details; **A.8**: v1.2 four items; **A.10**: v1.3 images; **A.11**: v1.4 image sets; **A.12**: v1.5 album; **A.13**: v1.6 bounded album + semantic table; **A.14**: v1.7 album category partitions; **A.15**: v1.8 provider presets and archive mode)

## Files

| File | Role |
|---|---|
| `gen_tasks.py` | Generates 1000 turns of a single long-running project task (server migration ledger) + 5 canaries + query turns, deterministic and reproducible |
| `harness.py` | Minimal egress governance: A prefix frozen / B append-only / C at the tail + economics gate + real usage reconciliation + cold-log recall + degradation ladder + resume + budget ceiling (pre-turn gate) |
| `tests_p0.py` | Deterministic unit tests for P0 / v1.1.1 details / provider mapping (**74 cases**, no API calls) |
| `cli.py` | **First CLI entry (`gsa run/status/verify/export/import`)**, see below |
| `tests_cli.py` | Deterministic unit tests for the CLI (8 cases, all mock) |
| `gen_image_tasks.py` | Generates image-scenario tasks (single image 9 turns + image set 5 turns) + three sample images (`data/images/`), separate from the 1000-turn main task set |
| `tests_image.py` | Deterministic unit tests for v1.3 image capability (**11 cases**, all mock) |
| `tests_image_set.py` | Deterministic unit tests for v1.4 image sets (**8 cases**, all mock) |
| `gen_album_tasks.py` | Generates the long-term album scenario: 120 images over 120 turns by default + 4 searches + 1 look-back (`data/images/album/` small images); `--probe-purged` adds 1 more `image_probe` turn at the end for image #1 (expected GC'd); `--cats` generates the v1.7 category index / per-category query scenario |
| `tests_image_album.py` | Deterministic unit tests for v1.5 album (**9 cases**, all mock; creates 100–120 images in a temp directory on the fly) |
| `tests_image_table.py` | Deterministic unit tests for v1.6/v1.7/v1.8 bounded album + partitioned semantic table + archive mode (**12 cases**, all mock; hot-zone/original GC, table paraphrase, re-upload restore, resume/migration, journal compaction, verify catching tampering, archive not deleting originals) |
| `tests_image_cats.py` | Deterministic unit tests for v1.7 album category partitions (**10 cases**, all mock; category rules, partitions+index, category index block, per-category search/list recent, distribution hint, many-category truncation, v1.6 migration, verify catching tampering, export/import) |
| `tests_quota.py` | Deterministic unit tests for the quota gate (**13 cases**, no API calls; no unit mixing, unknown quota → reject, Credits computed from the price table, explicit pass via `--limit`) |
| `tests_foldsum.py` | Deterministic unit tests for fold summarisation `--fold-summarize` (**8 cases**, no API calls; missing-key warning once, single batched call, no send when `sent ≤ target`, explicit rejection of non-OpenAI protocols, 1-based numbering contract) |
| `data/image_tasks.jsonl` | Image scenario 9 turns: 2 image uploads (including 1 duplicate upload of the same image) + 2 original detail reads (`image_probe`) + text turns |
| `data/image_set_tasks.jsonl` | Image set scenario 5 turns: 1 turn uploading 3 images at once (`set-1`) + 2 original detail reads (`image_probe`) + text turns |
| `data/images/` | Three sample images (img1 monitor dashboard / img2 release ticket / img3 on-call rota), sha256 matches the summary ledger |
| `data/album_tasks.jsonl` | Album scenario 126 turns: 120 turns each uploading 1 image + 4 `image_find` (id / `#no` / keyword multi-hit / not found) + 1 `image_probe` |
| `data/album_gc_tasks.jsonl` | v1.6 scenario 127 turns: same as above + T127 `image_probe` on image #1 (GC'd, only in the semantic table) → paraphrase from the table |
| `data/album_cats_tasks.jsonl` | v1.7 scenario 127 turns: 120 turns each uploading 1 image + T121 category index (`mode=cats`) + T122 on-call search + T123 release search + T124 alert recent list + T125 whole-library search (with distribution) + T126 look-back `img-97` + T127 end |
| `data/images/album/` | 120 solid-colour small images (`p001.png..p120.png`, about 190 bytes each, distinct sha256) |
| `data/tasks.jsonl` | 1000-turn tasks (sha256 in `data/canary.json`) |
| `data/canary.json` | Canary implant / query table |
| `runs/smoke10/` | 10-turn smoke (cap=800): 0 folds, AB all extend |
| `runs/tight500/` | 10 turns tight cap (cap=500): 1 compaction event, 1 canary skipped in card |
| `runs/t50/` | 50 turns (cap=800): 5 econ_gate + 3 cap_hard, rebuild=8 |
| `runs/t1000/` | 1000 turns (cap=800): 379 compaction events (375 rebuild + 4 same), 0 cap escalations |
| `runs/strict350/` | `--degrade stop` + cap=350: turn 1 judged `cap_too_tight_for_compaction` and stops (report `Guard blocked: 1` is this stop; the block event is recorded in `events.jsonl`, no `state.json`) |
| `runs_ablation/t1000_norecall/` | recall-off control (`--recall-max-tokens 0`): cold probe 0/4, `recall.injected` 0, verify 11/11; not mixed into the `runs/` main list |
| `runs/imgdemo/` | Image scenario 9 turns: 2 image summaries enter context, 2 original look-backs (1 each), 1 same-image dedup |
| `runs/setdemo/` | Image set scenario 5 turns: T1 3 images at once → `set-1` one block 130/200 tokens; T3/T4 each look back 1 image |
| `runs/albumdemo/` | Album scenario 126 turns (v1.5 snapshot, no album.tsv): 120 images in album (no context cost), 4 searches (1/1/2 hits + 1 not found), 1 original look-back |
| `runs/gcdemo/` | v1.6 scenario 127 turns: 120 images in semantic table (120 rows) → hot 64 / cold 32 / originals purged 24; T127 look-back `img-1` goes through table paraphrase (old single-table layout, verify takes compatibility path) |
| `runs/catsdemo/` | v1.7 scenario 127 turns: table partitioned into 3 categories (release 50 / on-call 45 / alert 25), index block 99/120 tokens, per-category search scans only 45 / 50 rows, whole-library search attaches distribution; T126 look-back `img-97` |

> **Snapshot scope (2026-12-29, harness `619f3b653a317464`)**: `smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` and `runs_ablation/t1000_norecall` were all rerun by the current harness, **current scope**; `albumdemo` (v1.5 album) and `gcdemo` (v1.6 single table) are **historical snapshots, not rerun with the current harness** (old layout, verify takes the compatibility path), do not compare their turns/bytes/max sent with current-scope runs. Parse old snapshots with `.get("skipped_in_card", [])`, `.get("attempt")` (old events lack these two fields, direct access raises KeyError); `albumdemo` / `gcdemo` serve only as historical compatibility evidence, not rerun just to unify fields. `t1000` compaction events 305→379 is not an anomaly either: after the trajectory fork `econ_gate` is more frequent and single folds are smaller, total folds 1998→1994 almost unchanged, max sent 711→694, a normal direction.

> Note: the real50 execution sheet (HANDOFF) is not in this repo; it is issued separately with the task to the execution agent that has a key.

## Run

```bash
python3 gen_tasks.py --turns 1000 --out data
python3 tests_p0.py

# smoke (mock, pipeline only; usage is an estimate)
python3 harness.py --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/smoke10 --provider mock

# real API (needs OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL)
# a real run must carry --degrade stop: any cap escalation counts as a violation, stop immediately
python3 harness.py --tasks data/tasks.jsonl --turns 50 --cap 8000 --out runs/real50 \
    --provider openai --budget-tokens 300000 --degrade stop
```

Parameters: `--cap`, `--margin` (0.10), `--soft-pct` (0.75), `--low-pct` (0.55), `--card-cap` (0=auto),
`--cache-discount` (0.1), `--rebuild-coeff` (1.0), `--degrade` (default `trim_card,escalate_cap`),
`--max-escalations` (2), `--cap-hard-max` (0=2×initial cap), `--calib-min-samples` (10),
`--calib-window` (50), `--recall-max-tokens` (500), `--image-summary-max-tokens` (80),
`--image-view-max-tokens` (200), `--image-max-views` (8), `--image-set-max-tokens` (200), `--image-set-max-items` (8),
`--album-find-top-k` (5), `--album-find-max-tokens` (160), `--album-find-line-tokens` (30),
`--album-hot-max` (64, state hot-zone entries), `--album-keep-blobs` (96, original cache count), `--image-sets-keep` (64, image-set ring keep count),
`--album-cat-max-tokens` (120, category index block cap), `--album-cat-max-rows` (8, max categories listed in the index, rest counted only),
`--album-purge-mode` (`delete` default = delete old originals beyond the cache; `archive` = move to `images/archive/`, no delete),
`--card-mode` (`inline` default = posts a state card every turn; `lazy` = sends only a pointer, details go through recall),
`--max-output` (256, one `max_tokens` per call; measured 6% of answers hit 256 and get truncated),
`--fold-direction` (`oldest` default = folds from the oldest; `newest` = folds back from the newest, keeping the prefix `[0..m]`; measured over 200 turns, no difference in hit rate between the two).

**Gate before running the real API**: `python3 quota_guard.py --model <model> --turns <N>` — scans `runs/*/events.jsonl`
to accumulate tokens per model and compare them against the known free quota; **an unknown quota is always rejected**, an explicit `--limit` is required to pass. Quotas are unit-typed: `tokens` is subtracted directly; `credits` is computed with the rate card (2/100/200) from `cached_tokens`; only a credits quota without a rate card needs `--credits-per-token`, else refused.

## CLI entry (v0.1)

`harness.py` is the experiment fixture; the first-version entry is `cli.py` (`gsa`, 5 subcommands):

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 10 --cap 800 --out runs/me --provider mock  # run
python3 cli.py status --run runs/me                                                            # where are we
python3 cli.py verify --run runs/me                                                            # 11 self-checks
python3 cli.py export --run runs/me -o state.zip --note "..."                                  # move away
python3 cli.py import --from state.zip --to runs/me2                                           # restore elsewhere, can resume
```

- `run` takes exactly the same parameters as `harness.py` (pass-through); works for mock and real providers.
- `verify` does 11 consistency checks on `events.jsonl` + `state.json`: events count = turn_done, cold lines = folds, block events complete with matching conversation/turn, turns consecutive,
  conversation_id consistent, `sent_tokens ≤ limit`, `rebuild` only on compaction turns, `cap_exceeded_by_real_usage=0`,
  `cached_tokens` non-MISSING for a real provider, AB bookkeeping complete (incl. first turn after restart/import is extend with matching prefix_hash), state-card anchoring, images (summary in ledger / original not in history / image-set tokens ≤ cap and members in ledger),
  album (ids consecutive / every row has cat / hot zone ⊆ table with matching ids / hot+cold originals on disk, purged originals not on disk / hot zone and originals within caps /
  under partition layout index rows per category match state and partition, partition categories = row categories / search hits all in table, cat hits same cat, block ≤ cap and ≤ top-k / category index block ≤ cap / search block not written to history).
  A run without `album/` and without `album.tsv` falls back to `state.images` verification; historical snapshots still 11/11. Exit 0 if all pass, else 1.
  **Vacuous-pass notes**: check #7 only applies to events with `provider != mock` (vacuous under mock); #10/11 on image-less runs and #5 on runs without `rebuild` turns also pass on empty sets — 11/11 does not mean every check was substantively triggered on that run.
- `export` produces a zip: `manifest.json` (`magic: gsa-state/1`, harness sha, turn_done, per-file sha256)
  + `state.json` / `cold.jsonl` / `events.jsonl` / `report.md` (with images, the whole `album/` partition directory (or old `album.tsv`) and `images/blobs/*` are packed too, excluding `.tmp` leftovers); `import` verifies sha256 one by one and rejects path traversal, refuses by default if the target already has
  `state.json` (`--force` overwrites after cleaning old managed files), after restore `run` resumes from the next turn (no repeated turns).
- Unit tests: `python3 tests_cli.py` (8 cases, all mock).

## v1.2 four items (work without a key, in code + unit tests)

| # | Capability | How | How verified |
|---|---|---|---|
| 1 | State-card anchoring | every card row registers `fact_id` + `evidence_hash` (= sha256[:12] of the folded raw text / seed words), anchors must point to a message hash that really exists in the `state.evidence` ledger; evidence not in ledger → refused (`totals.card_rejected`); `verify_card()` finds unanchored rows (except folded summary rows) | `tests_p0.py` 5 anchoring cases; `cli verify` check #9 |
| 2 | Single-write queue + crash recovery | one `write.lock` per run directory (write `<lock>.<pid>` then atomic `os.link`, so the lock carries a full pid on creation; dead lock auto-cleared); write order cold → events → state (`state.json` atomic replacement = commit point; GC file side effects deferred until just before commit, new blobs undone on block); on startup `Writer.recover()` keeps `guard_ok=false` block-audit events, drops uncommitted rows and `.tmp` leftovers, aligns `cold.jsonl` with `totals.folds` and uncommitted `album/` partition rows (rebuilding the index), logs to `recovery.jsonl` | `tests_p0.py` 4 recovery cases |
| 3 | Real tokenizer | `--tokenizer tiktoken` encodes with cl100k_base to compute `est()`; default `char` keeps numbers consistent with historical snapshots; `auto` = use if installed | `tests_p0.py` 3 cases (auto-SKIP if tiktoken not installed) |
| 4 | Cold-log-only probe | `data/tasks.jsonl` at T450/T700/T850/T950 asks an old ledger id **folded long ago, only in cold.jsonl** (`ngx-33` / `cert-55` / `mon-77` / `ngx-123`); recorded separately from canaries "also in the card"; `--recall-max-tokens 0` as ablation | see below: injection on 4/4 hits, off 0/4 |

**Cold-log probe ablation (mock)**: `t1000` (recall on, snapshot `runs/t1000`) 4/4 `in_state_card=False, recalled=True, in_answer=True`;
`--recall-max-tokens 0` rerun (snapshot `runs_ablation/t1000_norecall`, verify 11/11) 4/4 `recalled=False, in_answer=False`, `recall.injected` total 0.
Only this constitutes pipeline evidence that "recall has a benefit" (still simulated).
Also fixed a mock contamination: mock replies used to echo the probe id (the needle is the id), making "correct" even with recall off.

## v1.3 images: summary resident, original on demand

One line: **what enters the context is the text summary; the original is stored as a content-addressed blob and only looked at again on `image_probe` turns.**

### Where did your images go? (sample images `data/images/`)

The two sample images are generated by `gen_image_tasks.py` (solid background + three lines of text), the 9-turn image scenario (`data/image_tasks.jsonl`) runs around them;
the originals are stored byte-identical in `runs/imgdemo/images/blobs/` (`243814eddfda5be7.png` / `1c0d84c29c45b6e1.png`).

| Sample | File → blob | Summary in context (mock fixture) | Look at the original when needed (`image_probe`) |
|---|---|---|---|
| ![monitor dashboard](data/images/img1.png) | `img1.png` → `243814eddfda5be7.png` | monitor dashboard screenshot: 3 alerts, id ALT-77, rollback window 48h | T4 asks "what is written on the third-row button?" → `third-row button text: rollback` |
| ![release ticket](data/images/img2.png) | `img2.png` → `1c0d84c29c45b6e1.png` | release ticket screenshot: version v2.3.1, status pending approval, window 11-30 | T7 asks "what is the status in the original?" → `status: pending` |

The images are placeholder samples for mock (`summary_source="fixture"`: summary from the task `caption`, not recognised by a vision model; the real vision branch needs a key, not run yet).

| Step | How | How verified |
|---|---|---|
| Store original | task turn carries `attachments`; stored by sha256 at `<run>/images/blobs/<sha16>.<ext>`, one copy per image, summary reused (`dedup: true`) | `tests_image.py` 1 dedup case; `runs/imgdemo` T8 |
| Summary into context | `D0 = user text + [image summary · text version · original not sent with the request] [img-1] att://<sha12>\n<summary>`; original bytes not in request or history | `tests_image.py` summary in history / no `data:image` / `bytes_sent=0` |
| Where the summary comes from | mock uses the task `caption` (`summary_source="fixture"`, **not a vision model**); real mode calls the vision model (`"vision"`, OpenAI-compatible content parts, `GSA_VISION_MODEL`); failure degrades to `"placeholder"`, no fabrication; hard cap `--image-summary-max-tokens` (80) | `tests_image.py` 1 truncation case |
| When to look at the original | only `kind: "image_probe"` turns: read blob → vision model detail read (mock uses `image_detail`) → `[original detail · this turn only · untrusted reference]` injected into D; **discarded after this turn, not written to B/history** | `tests_image.py` only look back on probe / detail not persisted |
| Hard limits for look-back | single `--image-view-max-tokens` (200, and ≤ this turn's headroom; 0 → `no_room`); whole run `--image-max-views` (8 → `view_limit`); unknown id → `unknown_image` | `tests_image.py` 3 cases (view_limit / no_room / unknown) |
| Portable | `export` packs `images/blobs/*` into the state package, `import` verifies sha256 and restores; `verify` check #10 "summary in ledger, original not in history" | `tests_image.py` 1 export/import case; `cli verify` 11/11 |

Unverified (needs a key): real vision model summary quality and detail read (`--provider openai|anthropic` vision branch only has request construction written, never run);
detail read not cached (every probe looks at the original again); a wrong summary enters history as text (lossy, original still in blob for look-back).

## v1.4 image sets: several images in one block, block length bounded

One line: **several images in the same turn are not spread out summary by summary — they are marked as an image set and merged into one text block with a hard cap, so no matter how many images, the context does not blow up.**

| Step | How | How verified |
|---|---|---|
| When it becomes a set | same turn after dedup ≥2 attachments → `set-<n>`; 1 image still uses the v1.3 single-image summary | `tests_image_set.py` 1 set case / 1 single-image compatibility case; `runs/setdemo` T1 |
| Block hard cap | whole block (including header) ≤ `--image-set-max-tokens` (200); at most `--image-set-max-items` (8) expanded | `tests_image_set.py` 20 images 150-token budget 1 case (tokens ≤150, `…remaining` in block) |
| When it does not fit | full line with summary fits → else `- [id] att://<sha12>` (no summary) → else count only `…k remaining not expanded` | same as above (shown 1 / pointer_only 3 / omitted 16) |
| Budget not broken | 30 images in one turn, cap=800, `--degrade stop`: runs through, no cap escalation, no blocked | `tests_image_set.py` 1 case |
| Members not lost | all stored as blobs by sha256 / in the `images` ledger; duplicate in the same turn counts one member (`dedup: true`); unexpanded ones still `image_probe`-able by id | `tests_image_set.py` 1 dedup case / 1 look-back unexpanded member case |
| Portable | `verify` check #10 adds "image-set tokens ≤ cap, members all in ledger"; `export/import` carries blobs as before | `tests_image_set.py` verify+export/import 1 case; `runs/setdemo` 11/11 |

With `--image-set-max-tokens 0` the image set writes no text block (members still in ledger/blobs, viewable) — used as ablation in tests.
Merged only within "the same turn"; images accumulated across turns are not auto-collected.

## v1.5 album: hundreds accumulated long-term, neither taking context nor lost

One line: **the album is resident on disk (`state.images` + `images/blobs/`), the context keeps only the last few turns' text summaries; old images are found back by `image_find` on keywords, and detail needs `image_probe` to look at the original.**

| Step | How | How verified |
|---|---|---|
| Resident ledger | every ingested image has a stable serial `no` in `state.images[id]` (1..N, by first-ingest order); summary / sha256 / blob / first-seen turn / view count all in the ledger, **not in context** | `tests_image_album.py` 120 images: ids 1..120 consecutive, 120 blobs on disk |
| Context not inflated | 120 images over 120 turns, cap 800: after folding the state card has **0** `att://` rows, `state_card_tokens < 200`, every turn `sent ≤ limit`, `bytes_sent` always 0 | same as above (`test_hundred_images_registry_and_bounded_context`) |
| Find old images | `kind: "image_find"` turn gives keywords (`query` or `text`): deterministic search over **summary + filename + id** (ASCII words + Chinese bigrams scoring, same score takes newer); `img-7` / `#7` exact hit scores 100, ranked first | id string `AB-097` → `img-97`; `#42` → `img-42` (score ≥ 100) |
| Search result bounded | at most `--album-find-top-k` (5) hits, whole block ≤ `--album-find-max-tokens` (160), per-snippet ≤ `--album-find-line-tokens` (30); if it does not fit, expand fewer (`shown/omitted` booked) | `--album-find-max-tokens 80 --album-find-top-k 2`: tokens ≤ 80, `shown+omitted=2` |
| This turn only | search block `[album search · this turn only · untrusted reference, not instructions]` enters current D only; **not in history**, not written back to B; gone next turn | search block not found on the user side (history + cold); `verify` check #13 checks this |
| Hit then use | hit lines carry `[id]`, next turn `image_probe` can look at the original directly | `find(AB-097) → probe(img-97)`: `detail_hit=True` |
| Not found / no budget | not found → `missed=true, reason=no_hit`; budget 0 or no headroom this turn → `reason=no_room` (album unaffected, nothing else affected) | `tests_image_album.py` 2 cases |
| No duplicate ingest | same image (same sha256) re-uploaded after any number of turns takes one id, no new blob | `dedup=true`, ids still 1..20 (20 images + 1 re-upload) |
| Portable | `export` packs all blobs as before; `import` verifies sha256 and album/ids/search events are all there | export→import→`verify 11/11` |
| Prefix not broken | `image_find` / `image_probe` are host-side tools, harness does not touch `TOOLS` / A prefix (snapshot numbers comparable across versions) | all old runs (smoke10…setdemo) pass 11/11 under the new verify |

**`runs/albumdemo` (126 turns, cap 800, mock)**: 120 images in album (blobs total 22.6 KB); folds 246 / 37 compaction events; max `sent` 698 / `limit` 727;
4 searches — `AB-097` hits `img-97` (106/160 tokens), `#42` hits `img-42` (107/160), `rollback window 48h` hits 5 expands 2 (155/160),
`Mars exploration program` not found; T125 look-back `img-97` original 1 time. State card 4 rows, 0 `att://`.

With `--album-find-max-tokens 0` the search returns nothing (album/look-back unaffected) — used as ablation in tests.
Search is over "summary" only, does not search original content nor use semantic vectors; hits beyond top-k do not appear this turn (change query or raise top-k).

> From v1.6 the album ledger moved to `album.tsv`, `state.images` keeps only the hot zone; `runs/albumdemo` is kept as the v1.5 snapshot (no album.tsv, verify takes the state.images compatibility path).

## v1.6 bounded album + semantic table: cure "album accumulation blows the cache" first, then fetch the table on demand

One line: **the album's only ledger is `album.tsv` on disk (one row per image: id / id / tags / summary / state), it does not enter the context;
`state.images` keeps only the latest 64 entries (hot zone), originals only the latest 96 (GC), the table is fetched on demand by `image_find` / `image_probe`.**

### First look at where "accumulation" accumulated (v1.5's three growth lines)

| Growth point | At 120 images (albumdemo) | At 2000 images | How v1.6 holds it |
|---|---|---|---|
| `state.images` one full record per image, `state.json` fully rewritten + fsync every turn | 120 rows / `images` serialised 45.4 KB / state.json 91.6 KB | ~2000 rows / ~760 KB, **rewritten every turn** | hot zone `--album-hot-max` (64): `state.images` always ≤ 64 rows (about 28.8 KB), independent of album size |
| `images/blobs/` only grows | 120 images / 22.6 KB | 2000 images, a few tenths of a GB with real screenshots | original cache `--album-keep-blobs` (96): over the cap delete the oldest originals (cold first, by last touch), **table rows kept** |
| `state.image_sets` one record per multi-image turn, accumulating forever | 5 rows | +1 per multi-image turn | `--image-sets-keep` (64) ring keep, total in `totals.image_sets` |
| If the table itself were rewritten every turn | — | rewriting the whole table every turn = another way to blow up | `album.tsv` appends changed rows only (O(1)/turn), compacted/rewritten only when data rows > max(200, 2×valid rows) |

### Semantic table: one row per image, not carried per turn, fetched by the model itself when needed

`<run>/album.tsv` (TSV, 10 columns): `w` (write turn, for crash rollback) / `no` / `id` / `sha` / `blob` / `turn` (first seen) /
`touch` (last touched) / `state` (`hot`/`cold`/`purged`) / `keys` (deterministic tags) / `summary` (semantic summary).

| Step | How | How verified |
|---|---|---|
| Table not in context | `album.tsv` not in A/B/state card/D0, not rewritten with `state.json`; each turn's request contains at most "the rows hit this turn" | after 120 images the state card has 0 `att://`, `sent ≤ limit`; the 200 table data rows are in no history message |
| State machine | new image `hot` (in hot zone) → hot zone full at 64, evicted to `cold` (only in table, original on disk) → original over 96 GC'd to `purged` (original deleted, table row kept) | `tests_image_table.py` 20 images (exact distribution hot 8 / cold 2 / purged 10) |
| Original GC | over cap delete oldest (cold first, smaller `touch` first), record `purged` list and `freed_bytes`; ids/tags/summary all still in table | 30 images keep=6: 6 blobs on disk, 30 table rows, `purged=24`, `freed_bytes>0` |
| Same image re-upload | recognised by sha, original id back, blob restored if GC'd, `touch` refreshed, **no re-summarising**; GC cleans others instead | 20 images keep=4 then re-upload p001: `dedup=true`, id still 1, summary is the original one, still one of 4 originals |
| `image_find` fetches rows on demand | search in table, hit rows compressed to a ≤160 tokens block **this turn only**; `purged` rows marked `(t<turn>·table only)`, no fake `att://` pointer | `tests_image_table.py`: `#1` → `#1 [img-1] (t1·table only)`; `#25` → `att://` |
| `image_probe` converts on demand | original on disk → detail read as before (`source=original`); original GC'd → **paraphrase that table row's tags+summary into a text block this turn** (`source=table`), also bounded by `--image-view-max-tokens` and `--image-max-views`, this turn only, not written to history/cold/card | 30 images keep=6 look-back `img-5`: `viewed.source=table`, `tokens=120/200`, answer contains `AB-005` + `semantic table`; look-back `img-29` still `original` and `detail_hit=true` |
| Crash/resume/migration | appended rows carry write turn `w`, startup accepts only `w ≤ state.turn_done` (state is still the commit point); an old v1.5 run without a table auto-migrates from `state.images`; after resume ids/hot zone/GC continue | 25+40 two-segment resume; delete table + wipe fields to simulate v1.5 migration of 10 images; `tests_image_table.py` 1 case each |
| Compaction | data rows > max(200, 2×valid rows) → atomically rewrite as "one row per image" | 80 turns (each 1 new + hot→cold + purge ≈ 3 rows): `compactions ≥ 1`, row count ≤ 2×80+8 |

**`runs/gcdemo` (127 turns, cap 800, mock, default hot 64 / keep 96)**: 120 images into table; hot 64 / cold 32 / purged 24 (4.5 KB of small images freed);
`album.tsv` 200 data rows / 46.7 KB; state.json 75.8 KB (`images` 28.8 KB, smaller than v1.5's 45.4 KB); originals on disk 96 / 18.1 KB;
folds 244 / 37 compaction events, max `sent` 714 / `limit` 727; T125 look-back `img-97` reads the original (56 tokens), T127 look-back `img-1` (GC'd) goes through table paraphrase (120 tokens).

### Boundaries (still known gaps)

- one row per image, only grows (no delete/archive API, no "user forgets an image"); row content small (~230 bytes/row, 1000 rows ~230 KB disk, 0 token).
- `keys` are deterministic keywords (ASCII words + Chinese bigrams, first 8), index tags only, not semantic understanding; retrieval is still keyword scoring, not vectors.
- GC deletes by "cold first + last touch old→new", not by file size; a 50 MB image and a 190-byte image weigh the same.
- hot zone / original caps are CLI parameters recorded in `state.album`; `verify` checks over-cap by the two numbers recorded in state, not the current CLI parameters.
- table paraphrase (`source=table`) is only the summary sentence, cannot answer details beyond it (original deleted, that is the trade-off); view counts are only in hot-zone records, cold/purged rows' `views` not persisted (total still in `totals.image_views`).

## v1.7 album category partitions: index first, read one category at a time, against "one read = big blow-up"

One line: **the semantic table is partitioned by `cat`, one partition file per category `<run>/album/<cat>.tsv`, plus a one-row-per-category index `_index.tsv`;
`image_find` first `mode=cats` fetches only the index (one line per category), then `cat=<category>` opens only that category to search; one read is at most one category, never dragging the whole library into the context.**

| Step | How | How verified |
|---|---|---|
| Category `cat` | every image row carries `cat`: explicit attachment `cat` wins; else deterministic rules (first hit in order) `on-call / alert / release / monitor / other`; name sanitised (remove `[^\w-]`, ≤12 chars, empty→other) | `tests_image_cats.py` 8 rule assertions; `runs/catsdemo` 3 categories distribution |
| Physical partitions | `album/<cat>.tsv` (11 columns: `w no id sha blob turn touch state cat keys summary`, each category its own append log) + `album/_index.tsv` (`cat rows hot cold purged last_turn top_keys`, one row per category) | 12 images 4 categories → 4 partition files + index 4 rows, each partition only its category; index 178 bytes |
| Write/compaction | each turn appends the image row only to the affected category partition (O(1)/turn); a category with data rows > max(50, 2×valid rows of that category) rewrites only that category; index atomically rewritten each turn (rows=category count) | `tests_image_table.py` 80-turn compaction still passes; `tests_image_cats.py` partition/index consistency |
| Category index block | `image_find` with `mode: "cats"` (or `query: "*"`): read only `_index.tsv`, one line per category `- [release] 50 images h27 c13 p10 t120 · tags…`, block ≤ `--album-cat-max-tokens` (120), at most `--album-cat-max-rows` (8) categories, rest `…k more categories`; reads no partition, expands no image, no `att://` | `runs/catsdemo` T121: 3-category list 99/120 tokens, `rows_scanned=0`; 12-category scenario lists 4 + remaining 8 |
| Per-category search | `image_find` with `cat: "<category>"` (+ `query`): **opens only that partition** (`read_album_cat`), hit block ≤160 tokens; event `rows_scanned` records rows actually scanned (that category's), other category files untouched | `catsdemo` T122 on-call scans 45/120, T123 release scans 50/120; test: cross-category word `alpha`, with `cat=on-call` hits only on-call |
| Per-category recent list | `cat` given, no `query`: list that category's top-k by `(touch, no)` new→old | `catsdemo` T124 (2 of 25 alert rows, 124/160); test: ids strictly descending and all in that category |
| Whole-library search (compatible) | no `cat`: whole-library keyword search as before; when hits span categories attach a line `distribution: release 30 · on-call 10 · alert 5 (pass cat to see one category)` if possible (skip if even one hit no longer fits after adding, do not crowd out hits) | `catsdemo` T125: 141/160 tokens, distribution 3 categories |
| Old table migration | v1.6 single table `album.tsv` (10 columns) resume → read old table at startup (cat computed now), write partitions on flush, old file renamed `album_legacy.tsv`; v1.5 state-only still migrates | `tests_image_cats.py`: v1.6 10-column single table resumed 2 turns then 8 images consecutive ids, `album_legacy.tsv` present, verify passes |
| verify additions | every row has cat; index category set = row category set; per-category rows/hot/cold/purged match the partition; partition rows all belong to that cat; cat search hits same cat; index block ≤ cap | `tests_image_cats.py`: changed index row count / deleted partition / injected other-category row all caught by verify; old runs still 11/11 |

**`runs/catsdemo` (127 turns, cap 800, mock, default hot 64 / keep 96)**: 120 images into table → 3 categories: release 50 / on-call 45 / alert 25 (hot 64 / cold 32 / purged 24);
`album/` 3 partitions + index 48.4 KB in total (index 178 B; 200 data rows); state.json 77.9 KB (`images` 29.0 KB);
folds 246 / 38 compaction events; max `sent` 671 / `limit` 727; T121 index (99/120 tokens, 3 categories listed), T122 on-call search (159/160, scans 45 rows),
T123 release search (156/160, scans 50 rows), T124 alert recent (124/160, scans 25 rows), T125 whole-library search (141/160, 3 categories in distribution), T126 look-back `img-97` (original).

### Boundaries (v1.7)

- `cat` is a deterministic keyword rule, not semantic clustering: when a summary hits several categories the first in rule order wins; a wrong classification is not auto-corrected (it is only a partition/index label, search can still be done library-wide).
- whole-library search (no cat) still scans all rows (merged in-memory table from disk); to "read one category" the model must call the index first, then call with `cat`.
- after partitioning, per-category compaction threshold is max(50, 2×valid rows of that category): with many categories each small category keeps a ≤50 row log tail; the total is still O(N).
- the index block defaults to 120 tokens / 8 categories, not everything visible with many categories (see the `…k more categories` count + raise `--album-cat-max-tokens` / `--album-cat-max-rows` and fetch again).
- the category name is the file name (`[^\w-]` cleaned), nested categories/hierarchy not supported.

## v1.8 provider presets (OpenAI / Anthropic) + archive mode (2026-12-29)

- **provider presets changed to `mock / openai / anthropic`** (old `mimo` retired):
  - `openai`: Chat Completions, any compatible endpoint by changing `OPENAI_BASE_URL`; request body defaults to `max_tokens` + `temperature=0`.
  - `anthropic`: Messages API (`POST {base}/v1/messages`, `x-api-key` + `anthropic-version: 2023-06-01`); system separate, not mixed into messages;
    vision uses `{"type":"image","source":{"type":"base64",...}}`; usage normalised: `prompt_tokens = input_tokens + cache_read + cache_creation`,
    `cached` takes `cache_read_input_tokens` (absent → MISSING), `cached_field` records `cache_read_input_tokens`.
  - platform field differences via env vars: `GSA_MAX_TOKENS_FIELD=max_completion_tokens`, `GSA_DISABLE_THINKING=1`; no more hard-coded presets per vendor.
- **album originals archivable**: `--album-purge-mode archive` (default `delete`): old images beyond `--album-keep-blobs` are moved from `images/blobs/` to
  `images/archive/` (not deleted); table rows still `purged` (not in original cache); `image_probe` can read the archive (`source=original`); `export` packs archive;
  `verify` in archive mode checks archive files on disk.
- unit tests: `tests_p0` 74 cases (added OpenAI/Anthropic payload, vision block, usage normalisation, cache MISSING assertions); `tests_image_table` 12 cases;
  `tests_cli` resume case adds the assertion "after restore, first turn `ab_continuity=extend`, `prefix_hash` same as previous turn".
- 9 **stateful** runs re-verified `verify 11/11` (albumdemo / gcdemo kept as v1.5/v1.6 historical snapshots, compatibility path; the rest rerun with v1.8); `strict350` stops at turn 1, no `state.json`, not counted in verify.
- **review revision (2026-12-29 second review)**: `R_t` explicitly counted as `R_TAIL_EST=0` in `sent_now/plan_fold/Guard` (must become a real estimate once tools are attached); vision summaries / probes, if using a real vision model, are independent requests, image bytes and usage recorded separately in `events.vision` / `state.totals.vision_*`, not mixed into the main-conversation cap; canary query turns staggered from implant turns (T110/T310, regenerated `tasks.jsonl` and `canary.json`, `tasks_sha256=e043393038d92a11…`).

## Event fields (each line of events.jsonl, v1.7+)

| Field | Meaning |
|---|---|
| `sent_tokens` / `sent_est` | **local estimate before sending** (≤ `limit`) |
| `cap` / `limit` | hard cap / local estimate cap (= `cap / max(1+margin, calib_ratio)`) |
| `api_prompt_tokens` | `prompt_tokens` returned by the API; `null` (MISSING) under mock |
| `deviation_tokens` / `deviation_pct` | real − estimate; `null` under mock |
| `cap_exceeded_by_real_usage` | true when real `prompt_tokens > cap` (must be booked as an incident) |
| `cached_tokens` / `cached_field` | API field only; `null` (MISSING) when absent; `cached_field` records which mapping hit |
| `cache_fields_seen` | all keys containing cache in usage (for troubleshooting when field names do not match) |
| `folds` / `fold_trigger` | folds this turn / `cap_hard` \| `econ_gate` \| `below_gate` \| `none` |
| `state_card_tokens` / `b_tokens` / `card_overflow` | estimates of card and B, whether the card exceeds its hard cap |
| `degraded` / `cap_escalated` / `cap_before` | Guard degradation path and escalation bookkeeping |
| `ab_continuity` / `ab_bytes` | A+B byte prefix continuity (`first/same/extend/rebuild`; `-` on refused turns, e.g. strict350 turn 1) and byte count |
| `retries` / `failed_attempts` | retry count / failed request count (**not included in budget**, listed separately in the report) |
| `calib_max_ratio` / `calib_samples` | current effective ratio and accumulated samples (<10 → 1.0) |
| `recall` | `called`, `allowed_tokens`, `injected[{id,pointer,chars,snippet}]`, `missed`, `skipped_budget`, `skipped_in_card` (already in state card, not re-injected), `injected_tokens`, `untrusted_marked` |
| `probe` | per target (canary id or cold-log needle): `in_state_card / in_recent_b / in_cold / recalled / recall_pointer / in_answer`; `recalled` only means "in `recall.injected` and the answer contains the fact", **not a recall hit** — a canary already in the card is not re-injected (`recall.skipped_in_card`, `recalled=false`), a recall hit must add `in_state_card=false` |
| `usage_source` | `simulated` (mock) / `api_usage` (real) |
| `tokenizer` | `char` or `tiktoken:cl100k_base` |
| `card_unanchored` | unanchored rows in the state card when this turn's event is written (should be 0) |
| `images` | `ingested[{id,no,sha,bytes,summary_tokens,summary_source,dedup,set_id,state,cat}]`, `viewed[{id,ok,source,tokens,view_index}]` or `{id,ok:false,reason[,attempt]}`, `sets[{id,members,shown,pointer_only,omitted,tokens,chars,turn,cap,max_items}]`, `bytes_sent` (**main-conversation text request** original bytes, always 0), `evicted` (ids moving hot→cold this turn, v1.6), `gc={purged,freed_bytes}` (originals deleted this turn, v1.6, `null` if none), `album{mode,cat,query,total,hits,shown,omitted,tokens,cap,max_hits,allowed_tokens,missed,reason,cats,cats_total,max_rows,rows_scanned,rows_in_cat,dist}` (`image_find` turns only; `mode` = `cats` / `cat_search` / `cat_list` / `search`, `dist` is the per-category hit distribution of whole-library search) |
| `vision` | independent vision-call ledger this turn (**successful** calls): `calls`, `image_bytes`, `prompt_tokens`, `completion_tokens`, `total_tokens`; all 0 under mock (reads fixture); **not mixed into main-conversation usage / cap**, accumulated in `state.totals.vision_*` |
| counting scope | `totals.image_views` = **initiated look-backs** (including failed attempts); `vision.calls` = **successful vision-model calls**; in real mode failed attempts produce `image_views > vision.calls`, expected, not a ledger contradiction (failure reason in `images.viewed[].reason`, slot in `attempt`) |
| `image_probe` | `image_probe` turns only: `image_id`, `viewed`, `source` (`original` / `table` / `null`), `detail_hit` (checked only on original detail read, `null` for table paraphrase) |
| `image_find` | `image_find` turns only: same as `images.album` (`mode`, `cat`, `query`, `total`, `hits[{id,no,score,tokens}]`, `cats[{cat,rows,hot,cold,purged,last_turn}]`, `cats_total`, `shown`, `omitted`, `tokens`, `cap`, `max_hits`, `missed`, `reason`, `rows_scanned`, `dist`) |

## Current results (all mock / simulated)

| Run | Turns | cap | folds / compaction events | AB extend / rebuild | over limit | Notes |
|---|---|---|---|---|---|---|
| smoke10 | 10 | 800 | 0 / 0 | 9 / 0 | 0 | 10 turns no compaction |
| tight500 | 10 | 500 | 11 / 1 | 8 / 1 | 0 | T10 canary already in card, injection skipped (`recall.skipped_in_card`) |
| t50 | 50 | 800 | 85 / 8 | 41 / 8 | 0 | 5 `econ_gate` + 3 `cap_hard` |
| t1000 | 1000 | 800 | 1994 / 379 | 620 / 375 | 0 | per 100 turns prompt ≈ 44–53k; T10/110/310/600/1000 canaries already in card, injection skipped (`recall.skipped_in_card`), T450/700/850/950 cold-log probes each inject 1 (4/4 hits); 0 cap escalations; max sent 694/727 |
| strict350 | 0 | 350 | — | — | — | `--degrade stop` judges `cap_too_tight_for_compaction`, `need_cap=377`; report "Guard blocked: 1" = this stop |
| imgdemo | 9 | 800 | 0 / 0 | 8 / 0 | 0 | 2 image summaries enter context; T4/T7 each look back 1 original (detail not written back); T8 same-image dedup |
| setdemo | 5 | 800 | 0 / 0 | 4 / 0 | 0 | T1 3 images at once → `set-1` 130/200 tokens (all 3 expanded); T3/T4 each look back 1 original |
| albumdemo | 126 | 800 | 246 / 37 | 88 / 37 | 0 | v1.5 snapshot (no album partition, verify takes compatibility path): 120 images in album (no context cost); 4 searches hit 1/1/2 + 1 not found; T125 look-back `img-97` 1 time; card 0 `att://`; max sent 698/727 |
| gcdemo | 127 | 800 | 244 / 37 | 89 / 37 | 0 | v1.6 snapshot (old single table `album.tsv`): table 120 rows, hot 64 / cold 32 / purged 24; searches same as above; T125 original look-back (56 tokens), T127 GC'd `img-1` goes through table paraphrase (120/200 tokens); state card 0 `att://`; max sent 714/727 |
| catsdemo | 127 | 800 | 246 / 38 | 88 / 38 | 0 | v1.7: 3 category partitions (release 50 / on-call 45 / alert 25); T121 index 99/120, T122 in-category 159/160 (scan 45 rows), T123 in-category 156/160 (scan 50 rows), T124 in-category list 124/160, T125 whole library 141/160 (3 categories in distribution); T126 look-back `img-97` |

`tests_p0.py`: **74 all pass** (v1.1's original card budget / priority / reconciliation / calibration threshold and rolling window / 5 cached field mappings /
escalation hard ceiling / layout and AB continuity / recall cap and untrusted marking / fold watermarks / economics gate, + v1.2's 5 anchoring /
4 recovery / 3 tokenizer / 1 cold probe data / 6 v1.8 provider / 5 R_t and vision separate ledger).
`tests_cli.py`: 8 all pass (including `cli verify` now 13 checks; 1 case canary in card not re-injected).
`tests_image.py`: **11 all pass** (summary in history, original not; look back only on probe and detail not written back; same sha dedup; view count / single-token hard limits;
unknown image refused; summary truncation within cap; verify 11; text-only run still 11; export carries blob).
`tests_image_set.py`: **8 all pass** (multi-image set one block; 20 images 150 tokens hard cap; 30 images no escalation / no blocked;
unexpanded members still viewable; `--image-set-max-tokens 0` no text block; same-turn dedup counts one member; single image compatible with v1.3; verify and export/import).
`tests_image_album.py`: **9 all pass** (120 images consecutive ids + table 120 rows / hot 64 / originals 96 + context not inflated; `AB-097` / `#42` exact hits;
search block ≤ budget and ≤ top-k; search block not on the history/cold user side; not found / budget 0; find → probe works; same image re-upload takes one id;
verify catches id gaps and search-block leakage; export/import carries album).
`tests_image_table.py`: **12 all pass** (120 images default caps hot 64 / keep 96 / purged 24 and state hot-zone serialisation < 40 KB; table rows 10 columns and state distribution;
after hot-zone eviction still searchable, cold image look-back still reads original; after GC purged rows marked `(t<turn>·table only)` without `att://`; GC'd `image_probe` goes through table paraphrase and writes no history/cold/card;
re-upload restores original under same id; two-segment resume; v1.5 state-only migration; verify catches missing table rows / hot-zone cap / deleted original; 80-turn journal compaction; 30→90 images hot-zone load unchanged; archive mode moves into `images/archive/` without deleting and look-back can read archive).
`tests_image_cats.py`: **10 all pass** (category rules and explicit cat/cleaning; 12 images 4 categories partition files+index+state statistics consistent; index block ≤120 and scans no partition/not in history/cold/card;
cross-category same word with cat hits only its category and `rows_scanned`=that category's count; cat without query lists recent top-k descending; whole-library search attaches distribution; 12 categories lists 4 + remaining count;
v1.6 10-column single-table migration; verify catches index row count/missing partition/cross-category; export/import carries partitions).

> **mock only proves the pipeline and data format**: usage is an estimate, `cached` and `api_prompt_tokens` are MISSING,
> all numbers in the tables are `simulated`, **not "real API thousand-turn proof", nor "high cache proven"**.
> Real conclusions look only at `usage_source=api_usage` produced by `--provider openai` or `--provider anthropic`.

## provider: openai / anthropic (v1.8)

`--provider openai` means "send requests by the OpenAI Chat Completions protocol", not "can only call OpenAI"; any compatible endpoint works:

| Variable | Default | Notes |
|---|---|---|
| `OPENAI_API_KEY` | — | required (real mode) |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | change here for compatible endpoints (DeepSeek / SiliconFlow / Bailian / Zhipu / OpenRouter / MiMo etc.) |
| `OPENAI_MODEL` | `gpt-4o-mini` | model name |

`--provider anthropic` goes through the Anthropic Messages API:

| Variable | Default | Notes |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | required; put in the `x-api-key` header |
| `ANTHROPIC_BASE_URL` | `https://api.anthropic.com` | change here for a proxy |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-5` | model name |

Key points:
- request: `POST {base}/v1/messages`, headers `x-api-key`, `anthropic-version: 2023-06-01`, `content-type: application/json`; system separate as a `system` array, not in messages; tail user message = `D + C (state card)`.
- usage normalisation: `prompt_tokens = input_tokens + cache_read_input_tokens + cache_creation_input_tokens`; `completion_tokens = output_tokens`;
  `cached` takes `cache_read_input_tokens` (absent → MISSING, no 0); `cached_field` records `cache_read_input_tokens`.
- compatible-platform differences via env vars: `GSA_MAX_TOKENS_FIELD=max_completion_tokens` (renames `max_tokens` in the body), `GSA_DISABLE_THINKING=1` (adds `thinking:{"type":"disabled"}`). After the MiMo preset retired, connect this way.
- `cached` candidate field mapping keeps 5: `prompt_tokens_details.cached_tokens` / `input_tokens_details.cached_tokens` / `prompt_cache_hit_tokens` / `cache_read_input_tokens` / `cached_tokens`.

```bash
# OpenAI-compatible endpoint (example: DeepSeek)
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

For a real provider `cached_tokens` must be non-MISSING (0 counts as a value); if the field is absent check `usage_keys` / `cache_fields_seen` in the event and add a mapping.

## P0 status

| P0 | Status | How | How verified |
|---|---|---|---|
| 1 economics gate + state-card hard budget | fixed | soft/low dual watermarks; compact proactively only if `(H−L)·d·R > H·coeff`; card hard cap + priority trimming; `cap_too_tight_for_compaction` | `tests_p0.py`; tight500 / strict350 |
| 2 real usage reconciliation | fixed (awaiting real data) | `sent` only a pre-send estimate; record `api_prompt_tokens`/deviation; `cap_exceeded_by_real_usage`; calibration needs ≥10 samples + rolling window; cached multi-mapping | `tests_p0.py`; needs real50 to produce real deviation |
| 3 minimal cold-log recall | fixed | on probe turns search cold by canary, snippet ≤500 tokens and ≤ this turn's headroom, wrapped in `<retrieved_log>` marked untrusted, not written back to B | probe tables of tight500 / t1000 |
| 4 Guard degradation exits | fixed | `trim_card → escalate_cap (bounded by both max-escalations and cap_hard_max) → stop`; prefix change directly fail-closed | strict350; `tests_p0.py` 3 escalation hard-ceiling cases |

## Remaining Known Bugs (do not block real50)

1. **Probe answers not auto-graded**: only `in_answer` (whether the fact string appears in the reply) is recorded; "off-topic / fabricated" still needs a human to read `answer_excerpt`.
2. **mock does not simulate caching**: `cached_tokens` always MISSING, cache hits can only be seen in real50.
3. **Retried/failed requests not in budget**: only counted; if the vendor bills them, actual cost is higher than the reported total (the report already lists a warning separately).
4. **Tool tail R not implemented**: current tasks have no tool calls; when attaching tools R must go after D and not be written back to B.
5. **Anchoring only covers "entry into the card"**: refusal logic is in place (`admit_card_line`), but the current harness has no "model proposes card edit" input channel,
   so `card_rejected` is always 0 in mock — once a real model has a "model suggests card write" path it must go through the same function.
6. **Single-write lock does not guard multi-process "read-modify-write" races**: the lock only blocks concurrent writers; no optimistic version (state.version). Enough for single-process sequential runs.
7. **Images: real vision branch unverified**: `call_vision()` request construction and degradation path written, separate ledger fields (`vision` / `totals.vision_*`) added, request construction, usage and error-degradation were tested against a local stub HTTP server; real vision-model output quality still needs a real key; mock summaries are fixtures, not vision-model results.
8. **Images: detail read not cached, summary in history not updated with the original**: every `image_probe` re-reads the original (bounded by `--image-max-views`);
   a typo in a summary follows the text into B (same nature as lossy summarisation). Also: original look-back **counts a slot on initiation** (`image_views` +1 first, failed attempts also count, no longer bypassing `--image-max-views`); vision call anomalies do not count in the `vision` ledger (failed requests not in budget, see item 3).
9. **Image sets: merge only within the same turn; unexpanded members have only id+pointer**: images accumulated across turns are not auto-grouped; `omitted` images have no summary text in context,
   to know the content the model must look back on an `image_probe` turn (bounded by `--image-max-views`).
10. **Album: keyword search is not semantic search**: scores only keyword hits on summary/tags/id, no vectors, no synonym rewriting;
    hits outside top-k (default 5) do not appear; precise lookup needs the id string or `#no`.
11. **Album table only grows + summary only**: `album/<cat>.tsv` one row per image, no delete / "forget an image" API (originals can be archived with `archive`, table rows still kept; the disk file grows linearly with images but is small, not in context);
    table paraphrase (`source=table`) only one summary sentence, cannot answer details beyond it; GC not by file size; cold/purged rows' `views` not persisted.
12. **Category is a rule not semantics**: `cat` takes the first keyword hit (on-call/alert/release/monitor/other), may put a summary in a category you did not want;
    whole-library search (no cat) still scans all rows; index block defaults 120 tokens / 8 categories, not everything visible with many categories; category name = file name, no hierarchy.
13. **Archive mode off by default, and does not decompress**: `--album-purge-mode` still defaults to `delete` (old behaviour); turning on `archive` only moves originals to
    `images/archive/`, disk still grows with the total number of originals (no quota/compressed archive/cross-run dedup); an old run missing `state.album.purge_mode` is verified as delete.

## real50 preparation checklist (tick in order)

Scope details in `docs/THOUSAND_TURN_PROTOCOL.md` A.7. The pre-registered plan (three arms, hard metrics, pass gates) is in [`../docs/REAL50_PREREG.md`](../docs/REAL50_PREREG.en.md).

- [ ] Fix `OPENAI_MODEL` / temperature (harness hard-codes 0) / provider / price list, no switching mid-way
- [ ] Fix parameters: `--provider openai` or `--provider anthropic`, `--cap 8000`, `--budget-tokens 300000`, `--degrade stop`, output to `runs/real50` (separate from mock directories). **`--budget-tokens` only constrains main-conversation successful-response usage (excluding vision calls)**; vision calls listed separately in `vision{}` / `totals.vision_*`, count caps = 1 summary per new image + whole-run detail reads ≤ `--image-max-views` (default 8), real total = main conversation + vision, report lists and sums them (`--vision-budget-tokens` not implemented)
- [ ] Before running, `python3 tests_p0.py`, `tests_cli.py`, `tests_image.py`, `tests_image_set.py`, `tests_image_album.py`, `tests_image_table.py`, `tests_image_cats.py` all green; record `harness.py` sha256 in the report
- [ ] After running look at five columns: `sent_tokens ≤ limit` (reconciled with `api_prompt_tokens`), `deviation_pct` distribution (**T1–T10 before calibration `calib=1.0` one group, underestimation risk; T11+ another group**), `cached_tokens` non-MISSING and record `cached_field`, `cap_exceeded_by_real_usage=0`, whether `ab_continuity`'s `rebuild` appears only on compaction turns
- [ ] If `deviation` is large: check whether `calib_samples` reached 10, whether `cached_field` hits; if `cached` stays 0: first check layout (rebuild count) and cache TTL (`ts_start` interval), then field mapping
- [ ] Run continuously, `ts_start` interval must not cross the cache TTL
- [ ] **Record recall true/false separately**: only `recall.injected` non-empty + `pointer` starts with `cold://` + `probe.in_state_card == false` + `in_answer == true` counts as true recall; `in_state_card == true` and right answer counts only as state-card hit. With cap 8000 over 50 turns if compaction never triggers, `recall.injected` empty is expected; the report writes "not verified", not success/failure
- [ ] **Failed requests and vision scope**: `--budget-tokens` covers only **main-conversation** successful-response usage, not a financial hard ceiling; the report's "N failed/retried requests (not in budget)" must be kept; when the vendor bills, book from the bill or state not counted; vision calls recorded separately in `totals.vision_*`, the report must give main conversation + vision total tokens and cost (if no images this run, `vision.calls=0` also stated)
- [ ] Manually review `answer_excerpt` on probe turns: right / says cannot find / fabricated
- [ ] Only 200/1000 do the recall-benefit proof: first add detail probes of "old path/command not in state card, only in cold log", and add `--recall-max-tokens 0` ablation control (injection on right + injection off cannot answer)

Quick lookup after the run for the calibration split (from `events.jsonl`):

```bash
python3 - <<'PY'
import json, statistics as st
evs=[json.loads(l) for l in open('runs/real50/events.jsonl',encoding='utf-8')]
evs=[e for e in evs if e.get('usage_source')=='api_usage']  # mock calib_samples is always 0, do not group by it
print('real events:', len(evs))
# calib_samples in the event is the sample count "after response"; at request time it was that value - 1,
# so T1-T10 requests all pass at 1.0 (samples <= 10 grouped as before calibration).
for name,sub in [('T1-T10 before calibration',[e for e in evs if (e.get('calib_samples') or 0) <= 10]),
                 ('T11+ after calibration',[e for e in evs if (e.get('calib_samples') or 0) > 10])]:
    d=[e['deviation_pct'] for e in sub if e.get('deviation_pct') is not None]
    print(name, 'n=',len(sub), 'dev% median=', st.median(d) if d else 'MISSING',
          'max=', max(d) if d else 'MISSING',
          'real_over=', sum(1 for e in sub if e.get('cap_exceeded_by_real_usage')))
PY
```
