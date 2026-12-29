# real50 pre-registered validation plan (2026-12-29)

> **Status: pre-registered, written before any real API call.** This repository still has 0 real API data points (`cached_tokens` / `api_prompt_tokens` are all `MISSING`).
> This file freezes the arms, metrics and pass gates before the real key is run; after the run we judge only by the rules written here, no post-hoc metric picking.
> Companions: [`docs/THOUSAND_TURN_PROTOCOL.md`](THOUSAND_TURN_PROTOCOL.en.md) (protocol A.14 / A.15) and the real50 checklist in [`experiments/README.md`](../experiments/README.en.md).

## 1. External reference case (not a GSA result)

A 2026-12-29 screenshot from an external DSH workbench (DeepSeek-V4.1-Flash High, 1829 turns / 21116 steps) showed:

| Item | Value |
|---|---|
| Total | 9285M tokens |
| Total price | ¥356.77 (about 0.0384 yuan per million tokens overall) |
| Input | 44.5M uncached + 9221M cache hits (99.52% hit rate) |
| Output | 16.6M (0.18% of tokens) |
| Averages | about 5.08M per turn, 0.44M per step; 2M in one turn ≈ ¥0.0794 in the screenshot |

What this image can show is only one thing: **high cache hit rate + Flash-tier pricing + a low output share** can push the unit cost of very long sessions very low.
It **cannot prove GSA**, and must not be cited as a GSA result; cite it only as an "external reference case (not measured in this repository)".

Two points must be stated together:

- The low price comes almost entirely from the 99.5% cache hit rate, not from the model being free; if the hit rate falls to 90%, the cost multiplies back up.
- Output is only 0.18% of tokens, but output is priced high (about two orders of magnitude above a cache hit); by money it is a rough **9%–15%** of the bill and cannot be treated as negligible.

## 2. Three arms (same model, same price table, same tasks, same parameters)

| Arm | Method | Role |
|---|---|---|
| B0 naive baseline | Put dynamic time/turn number into System every turn, or change the tool table often; no prefix protection | Shows the cost of an unstable prefix |
| B1 stable prefix, full history | Fixed prefix, append-only history, no trimming | Upper-bound hit-rate reference; the target GSA must beat |
| G GSA | Fixed A/B append-only; dynamic C/R at the tail; `sent ≤ limit`; compact when over; state card + cold-log recall; Guard stop | Verifies prefix and boundedness survive compaction/restart/degradation |

Note: arm G does `rebuild` on compaction, so its **hit rate need not be higher than B1**; acceptance compares "same-task cost + bounded long session + recoverability + Fail-Closed", not hit rate alone. B1 inevitably hits the cap or runaway cost as turns grow, and that is exactly what must be measured.

## 3. Hard metrics and where the verdict comes from

| Metric | Field / source | Verdict |
|---|---|---|
| Real cache hit rate | `cached_tokens / prompt_tokens` (API `usage`) | Report only, no win line; missing field is `MISSING`, never 0 |
| Local estimate deviation | `api_prompt_tokens` vs `sent_tokens` → `deviation_pct` | Report distribution; first 10 turns have `calib=1.0` and may underestimate, watch each turn |
| Egress bound | `sent_tokens ≤ limit` | Must hold on every turn (verify item 4) |
| Real overrun | `cap_exceeded_by_real_usage` | Must be 0 (verify item 6) |
| Compaction rebuild | `ab_continuity=rebuild` with `folds>0` | rebuild allowed only on compaction turns (verify item 5) |
| First turn after restart / import | `run_epoch` increments; first turn of a new epoch is `ab_continuity=extend` (rebuild only if that turn compacts), `prefix_hash` equals state | verify item 8 |
| Cache field visible | `cached_tokens` not `MISSING` (real provider) | verify item 7 |
| Canary / old-fact recall | State-card anchoring, `recall`, cold probe | Anchoring is verify item 9; cold recall is not covered by real50 (earliest T450), leave it to 450+ |
| Cost | Per-turn / cumulative API `usage` × public price table | Report three columns — uncached input / cached input / output — same basis as the external case |
| Task success rate | Human or fixed rubric | Report it, to prevent "saving tokens by ruining the work" |

## 4. Pass gates (pre-registered)

**Hard gates (any failure is a fail; no reweighting)**

1. `cli verify` 11/11 passes, and items 4 / 5 / 6 / 7 / 8 are materially triggered on real data, not vacuous.
2. `sent_tokens ≤ limit` on every turn, `cap_exceeded_by_real_usage = 0`.
3. Real provider `cached_tokens` is not `MISSING` (the field exists and was recorded).
4. `rebuild` appears only on compaction turns.
5. The first turn after every restart / import has `ab_continuity=extend`, `prefix_hash` equal to state, and `run_epoch` incremented.
6. No unplanned `prefix_changed` stop; any Guard stop is a designed reason with a full audit event.

**Observations (report only, no "must win")**

- Hit rate, per-turn / cumulative cost, `deviation_pct` percentiles, compaction / rebuild counts, task success rate.

**Failures are kept too**: if it fails, write a result file with the stopped turn, reason and actual usage; do not change metrics and rerun. To change this plan, edit this file and bump the version first.

## 5. Scale and order

1. **real50**: 50 turns, `--cap 8000`, `--budget-tokens 300000`, `--degrade stop` → `runs/real50`.
2. If it passes, **200 turns** to see post-compaction hit rate and cost.
3. Then **450+ turns**, which is where cold-log recall and post-compaction hits are covered.
4. Do not start with 9 billion tokens; buy real `usage` and cache fields at small scale first.

Coverage boundary of real50: it does not cover cold-log recall (earliest cold probe at T450) or images/album (unless a separate image arm is opened). `recall.injected` being 0 within 50 turns does not mean recall is broken.

## 6. Reproduction commands

```bash
OPENAI_API_KEY=sk-xxx python3 cli.py run --tasks data/tasks.jsonl --turns 50 \
  --cap 8000 --out runs/real50 --provider openai --budget-tokens 300000 --degrade stop
python3 cli.py verify --run runs/real50
```

(`--provider anthropic` works the same way; `OPENAI_BASE_URL / OPENAI_MODEL` can point to any compatible endpoint.)

## 7. Citation discipline

- The external screenshot may only be cited as "external reference case (not a GSA measurement)"; do not present it as ours or mix it with this repository's numbers.
- Until the real key has been run, `mock` numbers are marked `simulated`, and `cached_tokens` / `api_prompt_tokens` are marked `MISSING`.
- Do not promise a savings rate, and do not promise a hit rate above the stable-prefix baseline; report measurements only.

---

> Version: v1 (2026-12-29). Any change to this file must update all six versions (zh / en / zh-TW / fr / ja / ko) and the README document index.
