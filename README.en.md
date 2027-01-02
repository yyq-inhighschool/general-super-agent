# general-super-agent

<p align="center">
  <a href="README.md">🇨🇳 简体中文</a> |
  <a href="README.zh-TW.md">🇨🇳 繁體中文（Taiwan, China）</a> |
  <a href="README.en.md">🇬🇧 English</a> |
  <a href="README.fr.md">🇫🇷 Français</a> |
  <a href="README.ja.md">🇯🇵 日本語</a> |
  <a href="README.ko.md">🇰🇷 한국어</a>
</p>

> **Make one conversation last a lifetime: no new window, no broken continuity, API egress always bounded, cache never blown up.**

A **cross-host session shell + egress governance layer** for local agents.

Externally, the user sees one continuous session; internally, every request sent to the LLM API goes through hard trimming, budget reservation and per-turn auditing. Memory lives outside the context, hot/cold tiered, recalled on demand; state and logs can be exported, backed up and migrated.

**Main structure**: **session shell + portable state + reconcilable egress + minimal Guard**; the compressor is pluggable — host default, external implementation, or GSA's own. For adjacent implementations and coexistence boundaries, see [docs/RELATED_WORK.md](docs/RELATED_WORK.en.md); see §3.5 for a mechanism comparison.

![Status](https://img.shields.io/badge/status-design%20manifesto-orange)
![Stage](https://img.shields.io/badge/stage-pre--mvp-lightgrey)
![Claims](https://img.shields.io/badge/claims-none%20until%20verified-red)
![Scope](https://img.shields.io/badge/scope-local%20control%20plane-blue)

> **Status: Design Manifesto / WIP Placeholder.**
> This repository is at the architecture-convergence, pre-MVP stage. There is no production-ready product yet (what runs is the minimal harness in `experiments/`), and no performance, cost-saving, cache-hit or memory-accuracy number is claimed.
> Every future metric must come from real API `usage`, raw logs and reproducible scripts: no invented numbers, no cherry-picked windows, no mixed model baselines, no hand-edited logs.

**How to read this README**

| If you want to know | Look here |
|---|---|
| Overall idea, boundaries, current status | this file §1–§10 |
| Formal definitions of egress layout, invariants, memory tiers, Fail-Closed | [docs/V1_CONTRACT.md](docs/V1_CONTRACT.en.md) |
| How the thousand-turn experiment is verified, what each version changed (Appendix A.1–A.15) | [docs/THOUSAND_TURN_PROTOCOL.md](docs/THOUSAND_TURN_PROTOCOL.en.md) |
| The runnable harness, unit tests, demo runs, parameters | [experiments/](experiments/) |
| External benchmark adapter (LongMemEval, the 1500-question set benchmarked against billion-context) | [benchmarks/](benchmarks/) |
| **Contributor guide (what to do / avoid / how to run)** | [CONTRIBUTING.md](CONTRIBUTING.md) |
| The image line (summary / image set / album / category partitions) | the "Where did your images go?" section below + protocol A.10–A.14 |
| Point-by-point review comments and responses (2026-12-29) | [docs/REVIEW-2026-12-29.md](docs/REVIEW-2026-12-29.en.md) |
| real50 pre-registered validation plan (external reference, three arms, pass gates) | [docs/REAL50_PREREG.md](docs/REAL50_PREREG.en.md) |
| How state is exported, restored, and resumed after a crash | The "Export, restore, and crash resume: what you can actually take with you" section + [experiments/](experiments/) |

> Note: every doc under `docs/` has full translations alongside the Chinese original, made by adding a language suffix before `.md` (e.g. `V1_CONTRACT.en.md`, `.zh-TW.md`, `.fr.md`, `.ja.md`, `.ko.md`); this file links to the `.en.md` ones. This file is a full translation of `README.md`; if the two ever disagree, the Chinese original wins.

<details>
<summary>On this page</summary>

- [Align on a few terms first](#align-on-a-few-terms-first)
- [1. Why it is needed](#1-why-it-is-needed)
- [2. Why "General"](#2-why-general)
- [3. Core architecture (at a glance)](#3-core-architecture-at-a-glance)
- [Export, restore, and crash resume: what you can actually take with you](#export-restore-and-crash-resume-what-you-can-actually-take-with-you)
- [4. Five core principles](#4-five-core-principles)
- [Current measured status (2026-01-01, all real API)](#current-measured-status-2026-01-01-all-real-api)
- [5. What it is not](#5-what-it-is-not)
- [6. Roadmap](#6-roadmap)
- [Where did your images go?](#where-did-your-images-go)
- [7. Known boundaries (honest declaration)](#7-known-boundaries-honest-declaration)
- [8. Design manifesto](#8-design-manifesto)
- [9. Explicit switch, temporary GSA and error prompts (design, not implemented)](#9-explicit-switch-temporary-gsa-and-error-prompts-design-not-implemented)
- [10. FAQ](#10-faq)
- [License](#license)
- [Closing words](#closing-words)

</details>

---

## Align on a few terms first

These terms come up again and again below, so here is the plain-language version:

- **egress**: the one request GSA sends to the LLM API (HTTP body / messages). Not the model's output, not a network proxy.
- **egress trimming**: before sending, rewrite this request to within the hard limit: freeze A, append B, put volatile content at the tail C of the last turn D, folding old turns into the state card and cold log when necessary. It is a synchronous function chain (see §3.2), not a standalone service.
- **A / B / D / C / R**: A = frozen System + tool table; B = committed history (append-only); D = this turn's user input; C = state card / recall snippets / image blocks (this turn only, placed after D); R = tool calls and results of the current run.
- **state card**: a small block of structured facts (canary conventions, paths, ids, open blockers), each with a `fact_id` and evidence hash; it is the "summary" of folded old turns, not free-form prose written by the model.
- **cold log (cold.jsonl)**: the folded original text, stored only on local disk; the model can recall it by pointer, with caps, and it is not resent every turn.
- **Fail-Closed**: when the system cannot confirm "this send satisfies the limit and the prefix is consistent", it defaults to **not sending** and records the reason, rather than falling back to sending full history. The opposite is Fail-Open (send anyway on error).
- **economics gate**: before proactively compacting, do the math — only compact if "cache savings × remaining turns > one-off cost of rebuilding the prefix"; if it does not pay off, wait for the hard trigger `sent > limit` (§3.3).
- **tiktoken**: OpenAI's open-source BPE tokenizer (e.g. `cl100k_base`) that encodes text into token sequences for counting. GSA defaults to a coarse `char` fallback (**1 char ≈ 0.6 token is only a fallback constant, not a universal conversion — Chinese, English and code all differ**), and only enables it with `--tokenizer tiktoken`; real mode must calibrate `calib` against API `usage`; `sent_tokens` is only a pre-send guardrail.
- **GSA node / temporary GSA**: planned usage (not implemented): a temporary GSA forks from a memory node of the main GSA, works there, and does not merge its temporary memory back when done (§9).

---

## 1. Why it is needed

Long-conversation agents all eventually hit four walls:

1. **Context grows linearly**: every turn resends the history, so turn N carries N−1 turns of content and total consumption is O(N²). A bigger window only delays the collision; it does not change the curve.
   - What GSA does: trim before every send — stable prefix + committed history + current input + state card; the old original text stays in the local cold log and is not resent.
   - Where it lands: hard egress cap `sent_tokens ≤ limit`, recorded per turn in `events.jsonl`, checked by `cli verify`.
2. **Prefix cache gets broken by volatile content**: caching requires a byte-identical prefix. Put a timestamp, turn number, mood or current state into the System Prompt, or stuff the state card into system, and the prefix changes every turn — the Prefix/KV cache is void and the backend recomputes at full price.
   - What GSA does: segment A (System + tool table) is frozen byte-for-byte; volatile content such as the state card and retrieved snippets always goes after D in the last user message.
   - Where it lands: `ab_continuity` (`first / same / extend / rebuild`) recorded per turn; `rebuild` is only allowed on compaction turns.
3. **Memory either goes dirty or goes missing**: once summarised, critical paths / ids / return codes are the first to vanish; searching them back pours results into the context turn after turn, which becomes new garbage; worse, the model confidently invents paths and numbers that never existed.
   - What GSA does: the state card only accepts facts with evidence (`fact_id` + `evidence_hash`; rejected if the evidence is not in the ledger); the cold log is recalled by pointer, snippets are this-turn-only and marked untrusted.
   - Where it lands: `verify_card()`, `card_rejected`, `cold.jsonl`, `--recall-max-tokens`.
4. **To avoid blowing up, you keep opening new windows**: users are forced to copy handover summaries and start new sessions; "the same it" disappears and the continuity of relationship and project breaks.
   - What GSA does: one `conversation_id` externally; checkpoints / compaction / hot-cold switches all happen inside, invisible to the user.
   - Where it lands: the 1000-turn harness keeps the same `conversation_id` throughout — no new run, no manual handover.

> Externally, one conversation all the way;
> internally, every request has a boundary;
> memory externalised, recalled on demand;
> cache, state and failure paths all auditable.

---

## 2. Why "General"

Not "can do anything" general, but a **general shell**: decoupling the session shell, budget, audit and recovery from any particular host, model or application. Six dimensions below, each stating "what it does" and "what it does not promise":

**① Cross-host**
- What it does: the contract only defines "what the egress looks like" — segment order A/B/D/C/R, invariants, events and ledgers; specific clients are attached via adapters (contract §11, planned); the harness depends on no host UI.
- What it does not promise: no compatibility claim before measured coexistence in a target host; on conflict, "pick one of two modes".

**② Model-agnostic**
- What it does: provider presets `mock / openai / anthropic` (since v1.8). OpenAI uses Chat Completions (any OpenAI-compatible endpoint via `OPENAI_BASE_URL`), Anthropic uses the Messages API (`x-api-key` + `anthropic-version`, system in its own field, usage normalised); the cached field is matched against five candidate names in order; `prefix_manifest_hash` currently hashes only `SYSTEM + canonical_tools` (`model_profile` / `adapter_version` are contract targets, not wired in yet; changing model does not automatically trigger `prefix_changed`).
- What it does not promise: one context binds exactly one main model; two models may not read/write it at once; switching models requires an explicit handover (freeze old state → new run bound to the new model).

**③ Pluggable compressor**
- What it does: GSA does not implement compression algorithms; a compressor (host default / external / built-in) can only attach as an event of "summary + archive-range declaration + pointer + hash"; after attaching, GSA still owns budget, dual-field audit and export/restore.
- What it does not promise: some implementations are exclusive or yield when they detect another; rewriting the egress payload may be recognised as a compression proxy → pick one of two modes (contract §2.4), no compatibility claim.

**④ Portable state**
- What it does: one run exports to a zip: `manifest.json` (`magic: gsa-state/1`, `harness_sha`, `conversation_id`, `turn_done`, `cap`, `prefix_hash`, per-file sha256+bytes) + state / cold log / events / reports / album partitions / original-image blobs (and archive); `import` verifies sha256 per file, refuses by default if the target already has state (`--force` overwrites), and after import the next turn can resume.
- What it does not promise: no silent sync by default; cross-device only via offline export / import; model credentials and API keys are not carried.

**⑤ Rules separated from implementation**
- What it does: **rules** are the non-negotiable invariants in the contract — prefix frozen, B append-only, C after D, `sent ≤ limit` before sending, no card entry without evidence in the ledger, failures stop by default. **Implementation** is the tunable part of the harness — `cap`, `limit = cap / max(1+margin, calib_ratio)`, `soft/low` watermarks, `--tokenizer`, album hot size and cache caps, archive mode, category rules. Swapping implementation (e.g. a different tokenizer or compressor) must not violate rules; tuning parameters does not change rules, but the parameters of the run must be recorded in the report, otherwise two results have different baselines and are not comparable.
- What it does not promise: different parameters mean different baselines; old runs are not retro-fixed; reports must state the run's parameters and harness hash.

**⑥ Local user-space first**
- What it does: runs purely in user space, no Root / Shizuku / accessibility / system proxy / paid account; the threat model covers only our own bugs and misconfiguration.
- What it does not promise: no defence against malicious plugins, subprocess escapes or adversarial attacks (see §7).

**A real manifest snippet from a state export** (`runs/catsdemo` export, sha256 truncated):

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

`import` verifies each file in `files`; any sha256 mismatch is refused outright; after restore it continues from the next turn without repeating completed turns.

---

## 3. Core architecture (at a glance)

```text
[A stable prefix]     System Prompt + tool table (frozen bytes, protects the prefix cache)
[B committed history] legal message sequence of completed turns/runs (append-only)
[D_N current input]   current user input
[C_N this-turn state] state card / summary index / retrieved snippets (volatile, placed at the tail)
[R_t current tools]   assistant(tool_call) ↔ tool(tool_result) (kept within the current run)
```

### 3.1 Who may change each segment, and how long it lives

**A stable prefix**
- Content: System Prompt + canonical tool table (sorted by name, canonical JSON, UTF-8 NFC, no timestamps / turn counts / mood).
- Lifetime: the whole session.
- Rules: only an explicit prefix switch is allowed, producing a new `prefix_manifest_hash`.
- With the cache: the root of caching; only a byte-frozen prefix can hit.

**B committed history**
- Content: legal messages of completed turns.
- Lifetime: append-only.
- Rules: no deletion, no edits; compaction may do one explicit prefix rebuild, whose result folds into the state card.
- With the cache: extends by one segment per turn; the prefix stays continuous.

**D_N current input**
- Content: current user input (including this turn's image summaries).
- Lifetime: this turn.
- With the cache: sits after A+B.

**C_N this-turn state**
- Content: state card, recall / retrieval snippets, image-set blocks.
- Lifetime: this turn only (turn-ephemeral).
- Rules: may change every turn; never written back into B.
- With the cache: placed after D — next turn removes it and A+B+D stays continuous.

**R_t current tools**
- Content: tool calls and results of the current run.
- Lifetime: the current run (run-ephemeral).
- Rules: append-only within the run, always in pairs, order preserved.
- With the cache: after D; archived when the run ends.
- On timestamps / chain-of-thought: `R_t` is currently a stub and not implemented; harness messages store only `role/text`, **no timestamps and no chain-of-thought**, so there is no "time context of tool calls" to be re-read. By design, when tools are attached later only the tool name + result text go into R_t (chain-of-thought by default goes to the cold log / events, never into B); if a host provides chain-of-thought, follow "completeness first" — the cold log keeps the full version, and only verifiable results enter B.

Invariants (full version in contract §2.2):

- `prefix_manifest_hash = hash(system_prompt + canonical_tools)` (current implementation; the contract target also folds in `model_profile` and `adapter_version`, not landed yet). A change to SYSTEM or the tool table → new prefix key, never mixed with the old cache; changing the model does not change the prefix key today.
- C must come after D; R must come after D, and tool_call / tool_result must be paired and append-only.
- The valid cache boundary is only claimed up to D (and the appended part of A/B) — never "the whole sequence hits".
- Archiving at the end of a turn: without compaction, D is appended to B verbatim and C is discarded; with compaction, the state card / summary and the archive-range declaration are committed as one event, and the rebuild cost is booked separately.

### 3.2 The egress-trimming pipeline: what one request actually does

In the harness it is not an HTTP service but a synchronous function chain run before every model call; if it is later wrapped as an adapter, the equivalent interface is just "input → verdict + output":

```text
input: A(system, tools) · B(history) · D0(this turn's input + image summaries) · state_card · cap · policy(soft/low/margin/degrade ladder)
output: {send: true,  messages: [A..., B..., D+C], sent_tokens, folds, trigger, degraded}
      | {send: false, reason: cap_too_tight_for_compaction | prefix_changed | guard_blocked, record: event line}
```

One call goes through 6 steps in order (matching the main loop in `harness.py`):

1. **Assemble candidates**: `sent_now = est(A) + est(B) + est(state_card) + est(D_eff) + est(R_t)`; `D_eff` is D0 plus this turn's temporary blocks (recall / image retrieval / full-image read, each ≤ its own cap and ≤ this turn's headroom). `raw_tokens` records the pre-trim amount. **There are no tools yet and `R_t` is a stub (`R_TAIL_EST = 0`); once `R_t` is implemented, `est(R_t)` must be counted in `sent_now`, `plan_fold` and Guard too, otherwise the tool tail escapes the budget.**
2. **Feasibility**: `prefix + D0 + minimal card (canary)` must fit in `soft`, leaving 40 tokens for B (`B_RESERVE = 40`); if not, the configuration is infeasible (`cap_too_tight_for_compaction`) and does not spin; with an escalation policy it may `escalate_cap` (bounded by `--max-escalations` and a `2×cap` hard ceiling), otherwise stop.
3. **Whether to compact** (`cap_hard` / `econ_gate` / `below_gate`):
   - `sent_now > limit` → **`cap_hard`: forced**, ignoring economics; fold the oldest B turns: original text into the cold log, facts into the state card, once down to `low` (or B empty);
   - `sent_now ≥ soft` → pass the economics gate: only if `(H−L)·d·R_remaining > H·coeff` does `econ_gate` fire, otherwise `below_gate` holds the line.
4. **Guard**: recompute `sent_est` after folding; still over `limit` → `trim_card` (keep only the canary) → `escalate_cap` (if allowed) → otherwise `stop` (Fail-Closed, never over-send).
5. **Send**: only call the provider if `prefix_hash` matches and `sent_est ≤ limit`; `build_messages` / `anthropic_payload` put A in system, B in order in history, D+C in the last user message.
6. **Reconcile**: after the API returns, record `api_prompt_tokens / deviation_pct / cached_tokens` and update calibration from the real ratio; `upgrade` only applies to real usage.

Hard constraint (any failed step means no send): `sent ≤ limit` is a local pre-send estimate hard cap; real usage above `cap` is recorded as `cap_exceeded_by_real_usage` and the record is not destroyed.

**Budget scope**: `--budget-tokens` is only the **main-conversation budget** (accumulates only successful main-conversation response usage, excluding vision calls); vision calls are listed separately in `vision{}` / `totals.vision_*`, with a hard cap of 1 summary per new image (deduplicated, not re-called) + ≤ `--image-max-views` full-image reads per run (default 8; a slot is taken when a read is initiated). Real total = main conversation + vision; reports must list both and sum them, not just look at `--budget-tokens`. `--budget-tokens` is implemented as a **pre-turn gate** (check accumulated `prompt+completion` before each send, stop when reached), so the last turn may push the total past the line (by at most one turn's usage); it is not a token-exact hard cap.

### 3.3 When to compact: do the math, don't compact on a timer

```text
sent > limit                                → cap_hard    (must compact)
sent >= soft 且 (H−L)·d·R_remaining > H·coeff → econ_gate   (compact only if it pays off)
otherwise                                    → below_gate  (do not compact)
```

- `limit = cap / max(1 + margin, calib.max_ratio)` (`margin` defaults to 0.10); `soft = 0.75·limit`, `low = 0.55·limit`.
- `H` is occupancy at trigger time, `L` is the target after compaction, `d` is the cached-input discount (default 0.1), `R_remaining` is the estimated turns until the next rebuild, `coeff` is the rebuild coefficient. The break-even condition is roughly `10H / (H−L)` turns.
- **The economics gate in plain words**: compaction changes the A+B prefix, so the old cache is void from the start and the next request rebuilds at full price. So only compact proactively when "cache savings × remaining turns" exceeds "the cost of rebuilding once". Example: `H=600, L=400, d=0.1, coeff=1`; with 30 turns left, savings `(600−400)×0.1×30=600` and rebuild cost `600×1=600` — not worth it → hold; with 50 turns left, savings `1000 > 600` → compact.
- Once triggered, compact down to `low` (or B empty) in one go — never "trim one item at a time". If even the extreme fold (canary card only) does not fit in `soft` — i.e. `cap_hard` would fire every turn — the configuration is judged infeasible (`cap_too_tight_for_compaction`) and stops instead of spinning.
- **Why does "read only 50 turns + state card" still need compaction?** GSA has no fixed "50-turn window" parameter: B is all committed turns since the last tidy-up, and it grows every turn. 50 turns is only the size of the real50 validation; when B reaches `limit` it must fold — folding does not drop old turns but turns them into "a few state-card facts + cold-log text recalled by pointer", so that the next request really carries only a short recent excerpt. Compaction is "turning long history into short state", not an extra window mechanism.
- State card hard cap `min(cap·0.35, compactable space / 2)`, floor 80 tokens; the canary is never trimmed; the rest is filled in priority order `open blockers > paths/ids/numbers > recent changes > narrative`.
- "Pre-send estimate" and "post-send truth" are split: `sent_tokens` is a local estimate, and `api_prompt_tokens` plus deviation from the API are recorded separately; `calib.max_ratio` adaptively tightens `limit` from the max deviation ratio in the recent window.

> Status: the layout, compaction and Guard above are implemented in `experiments/harness.py` and pinned by 156 unit tests (9 suites) and `verify` passing on 34 of the 35 stateful runs (the 1 FAIL is a historical T10 defect in `real200_lazy`, which the check caught correctly) (`strict350` stops at turn 1 with no `state.json` and is not counted in verify). The `R_t` tool tail is a stub in the minimal harness (no real tools are called); `src/` (adapters, background summarisation, sub-agents) has not started — contract §11 is the plan.
### 3.4 Built-in compaction is not free: GSA manages the compaction spike

Treating host built-in compaction as zero-cost truncation is wrong. A real compaction usually **feeds 100k–200k tokens of old history to a model in one shot to produce a summary**; the call itself is expensive and has three hard costs:

1. **Single-shot spike**: a normal turn may be a few thousand tokens, while the compaction turn suddenly sends 100k–200k, often at full price on a cache miss.
2. **Cache break**: the summary replaces the old prefix, so the next request has a different prefix and the cache must be rebuilt — that bill lands on the first turn after compaction.
3. **Output and latency**: the summary itself must be generated; if the main model also thinks, output tokens and wait time on the compaction turn are amplified further.

So "built-in compaction + long stable prefix + hand-written double diary" saves **long-run average cost** (high cache hits, low output), not the compaction spike; the post-compaction amnesia is covered by the human diary. If GSA just waits for host compaction, it pays the same spike — no better than "built-in compaction + a diary".

GSA does not pretend to be a compressor, nor treat compaction as truncation; it brings the event under control, splits it small, books it separately, and keeps it recoverable:

| What to do | Where it lives in GSA | Status |
|---|---|---|
| Fold early in small steps, not one big fold at 200k | `soft = 0.75·limit` triggers the economic gate; `cap_hard` forces at `limit` at the latest | gate and hard ceiling implemented; **currently folds to `low` in one go; batched small-step folding not implemented** |
| Compaction also respects a hard cap / budget reserve | recompute `sent_est` after folding; if still over → `trim_card → escalate_cap → stop`; if even the extreme fold does not fit → `cap_too_tight_for_compaction` | implemented; it guards **send overflow**, the compaction call's own token budget is not separately booked yet |
| Downgrade the compaction call | summary on a cheaper model, thinking off, output capped, chunked | **not implemented** (`src/` not started; current text folding is deterministic local extraction `fold_line()`, no model call) |
| Separate ledger | compaction call booked under `compact{}` / `totals.compact_*`, separate from main dialogue and vision; `raw/sent` two fields show why a turn is expensive | vision is separate; **compaction ledger not implemented** (current folding makes no model call) |
| Double diary / pointer fallback | `cold.jsonl` + `cold://t<turn>/<hash>` bounded recall | implemented; details lost to the summary can be recalled |

In one sentence: built-in compaction shortens **later** requests, but the compaction action itself is still an expensive 100k-token event; GSA should not write another compressor — it should keep that spike inside the budget, split it into affordable small steps, book it separately, and make sure details lost to the summary can be recalled. Without these four, it is just "built-in compaction + a diary".

### 3.5 Where GSA sits among adjacent implementations

Placed beside native compaction, billion-context, live-compact, and weave, GSA first clarifies what it does not do: it does not write a compaction algorithm, nor treat compaction as truncation. It manages the outer ring of compaction — the session shell, egress budget, dual-field audit, state recovery and migration, and long-term image management. The table below lists only mechanisms that can be checked against public documentation, to locate differences rather than rank projects.

| Dimension | Native compaction | billion-context | live-compact | weave | GSA |
|---|---|---|---|---|---|
| Form | Built into the host | Proxy, 20+ clients | DSH plugin | DSH compaction engine | Cross-host session shell (design goal), pluggable compressor |
| Integration | Enabled with the host | Connected via baseURL proxy; certificate configuration in some setups | Built for DSH, paired with a specific version range | Built for DSH, designed around a single compaction engine | Independent of a specific host; host default, external compressor, or built-in all supported |
| Compaction trigger | Host threshold | When the model calls `compress` | Local rules first; L3 involves the model | Threshold + hysteresis; the model writes the summary | Before sending: `sent > limit` forces `cap_hard`; `soft` watermark passes the economic gate |
| Failure & recovery | Managed by the host | Proxy layer handles compaction and restoration | Forces spill to disk before compaction; refuses to switch if verification fails | Transactional replacement + WAL archive + deterministic audit | Writes in order `cold → events → images → state.json`; atomic replacement is the commit point; `recover()` aligns on startup; failures follow `trim_card → escalate_cap → stop` |
| Portability | With the host | Reversible, searchable summaries; runs inside the proxy model | Local shadow files / archives; runs inside DSH | zstd WAL + BM25F recall; runs inside DSH | `state`, cold log, and album can be `export` / `import`; portable across devices and accounts; first imported turn checked by `verify` |
| Budget & ledger | Host-side accounting | Public benchmarks and author reports | Public benchmarks and author reports | Public benchmarks and author reports | `raw/sent` dual fields + reconciliation against real provider `usage`; missing `cached_tokens` marked `MISSING`, never 0 |
| Images | No public information | No public information | No public information | No public information | Originals stored locally, 0 bytes in main-conversation requests; per-image summary ≤80 tokens, per-turn image set ≤200 tokens, classified album ledger, on-demand readback, originals can be archived |
| Implementation size | Built into the host | Proxy layer | Four layers, three tiers | Five layers, 20+ switches | Minimal harness runs; complex compressors can be plugged in |

Information on adjacent implementations comes from their public docs and author-reported figures; performance numbers follow each source. For images, no public information is available for the four.

**GSA's differentiators**

1. **Stability aimed at worst cases**: a crash loses only the current uncommitted turn; atomic `state.json` replacement is the commit point, and `recover()` aligns uncommitted lines and leftover `.tmp` on startup. Under the same prefix, the first turn after restart is still `A+B+D+C`, never rebuilt from scratch. At the 50-turn scale B is small, so elaborate machinery for cache loss is not worth it; summarizing before a planned restart and reading only the state card afterward is optional and not yet implemented.
2. **Decoupled from the host**: the compressor is pluggable and not tied to a particular host version; the pre-send hard cap runs every turn, and benefits do not depend on the model calling `compress` on its own. Cross-host adapters have not started (Phase 0).
3. **Images as assets**: originals stay local and main-conversation requests carry 0 image bytes; per-image summary ≤80 tokens, per-turn image set ≤200 tokens, classified album ledger, on-demand readback, and older originals can be archived.
4. **Reconcilable ledger**: `raw/sent/limit` is recorded each turn, and only provider `usage` is accepted after sending; missing fields such as `cached_tokens` are written as `MISSING`, never 0.
5. **Portable state**: state, cold log, and album can be packaged with `export` / `import`; import verifies every file's sha256 and resumes from the next turn after switching devices or accounts, with the first turn checked by `verify`.

**Boundaries that must be stated**

- GSA is still a Phase 0 harness (mock pass + 156 unit tests across 9 suites) **with `dsh-plugin/` already wired in and passing end-to-end for real**; for real API data see "Current measured status"; "stable, recoverable, portable" above are existing mechanisms and design goals, not real-world results.
- live-compact's forced spill and refusal to switch on verification failure, and weave's transactional replacement with deterministic audit, also recover state; GSA's difference lies in outer-ring governance, not in being the only one able to recover.
- billion-context also covers 20+ clients; the difference is integration method and compaction trigger, not breadth of coverage, and GSA's cross-host adapters are not built yet.
- Images are currently the clearest differentiator, but no public information is available for the other three; do not infer that they lack it.
- **There are closer external relatives out there (not implemented in this repository)**: CMV (arXiv:2602.22402, immutable JSONL snapshot DAG + Branch/Tree + three-phase pruning, self-reported 20% average reduction across 76 sessions), episodag (Git for AI Memory on SQLite+MCP), Memoria (MatrixOne CoW zero-copy snapshots). **"Snapshot nodes + temporary branches" is already a common pattern in 2026, not a design unique to GSA**; this repository's value lies only in writing the contract and the invariants clearly — the implementation is still zero. See [`provenance/2026-01-01-同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md).

### 3.6 The DSH plugin: connecting GSA to DeepSeek Harness (implemented 2026-01-01)

`dsh-plugin/` is an **installable DSH bundle** that folds + lazily injects the payload before the request goes out, with **zero lines changed at the protocol layer**.

**Why it has to go through `LlmAdapter.stream()`**: DSH's `llm/stream` request is deep-frozen (the source comment reads *read it, never rewrite it*), `agent/pre-step` only hands back `UserMessage[]`, and changing the provider in `agent/request` throws outright — **all 17 waterfalls checked, there is no second outlet**. The only viable opening:

```js
class GsaAdapter extends PiAiAdapter {
  async *stream(options) { yield* super.stream(gsaTransform(options)) }
}
```

SSE streaming, retries, tool blocks, images and error codes are all **inherited**; this plugin only swaps the messages.

**Acceptance (all measured for real)**:

| Item | Result |
|---|---|
| `test.mjs` unit tests | 7/7 |
| `verify.mjs` construction acceptance | 6/6 (`resolveModel` / `listModels` / key taken from the credential store / dispatch endpoint) |
| **End-to-end real run** | 1430t before transformation → **244t actually sent (−83% folded)**, and the model **repeated verbatim** the lazy-injection pointer |
| DSH install | `fiberPhase: active` |

**Known boundaries (honest)**: folding cuts only at complete `tool_call` ↔ `tool` pair boundaries with two-way orphan checks (R1), and its fixed notice never enters the frozen prefix A (R3); cold-log `recall` is not wired up, so folded tool results can only be re-run per the notice; `profiles` are hard-coded and not wired to `cordis.patch.yml`; `auth` is a stub — **the OAuth route is unavailable**.

---

## Export, restore, and crash resume: what you can actually take with you

GSA is not only about "how much goes out this turn". It also has to guarantee that when the shell crashes, the machine changes, or a directory is deleted by mistake, the state picks up where it left off and the books still balance.

One export produces a zip holding the whole resumable session:

- `state.json`: session state, `turn_done`, `history` (B), state card, `prefix_hash`, `calib`
- `events.jsonl`: per-turn ledger (`raw / sent / limit / folds / ab_continuity / recall` and real `usage`)
- `cold.jsonl`: the folded-away original text
- `report.md`: the report shipped with the pack
- image library: `album.tsv` or the `album/` partitioned directory, plus originals and archives under `images/blobs/` and `images/archive/`
- `manifest.json`: `magic: gsa-state/1`, `harness_sha`, `conversation_id`, `turn_done`, `cap`, `prefix_hash`, and per-file `sha256 + bytes`

Commands (current harness, run under `experiments/`):

```bash
python3 cli.py export --run runs/real50 -o real50.zip
python3 cli.py import --from real50.zip --to runs/real50-restored
python3 cli.py verify --run runs/real50-restored
```

What a restore can rely on:

- `import` verifies `sha256` file by file against `manifest.json` and refuses on the first mismatch; path traversal is refused. If the target already has a `state.json`, overwrite is refused by default and only `--force` overwrites and cleans up the old managed files.
- A restore does not redo committed turns; it resumes from `turn_done + 1`.
- With the same SYSTEM, the same tool table and the same model, a restart rebuilds the same frozen A; the first turn is `A+B+D+C`, `A+B` against the previous turn is `extend`, and `prefix_hash` matches. Changing model does not automatically trigger `prefix_changed` - it must be handed over explicitly.
- The atomic replacement of `state.json` is the commit point: after a crash `recover()` drops uncommitted lines and `.tmp` leftovers, returning state to the last complete turn. The persistence boundaries of the event log and the cold log are covered in §7 and `GSA/GSA-逻辑漏洞评审核对.md`.
- Export carries no model credentials or API keys, and does not silently sync across devices by default.

Boundaries and non-guarantees:

- Once the provider's cache TTL expires, requests go full price again; GSA only guarantees it does not carry extra history.
- It does not guard against physical disk damage, malicious plugins, or subprocess bypass.
- What exists today is file-level export/restore for the Phase 0 Python harness, not a host-level plugin wired into DSH; real API data still awaits `real50`.

Minimal recovery drill (at least once before release; mock is fine, no API quota spent):
`export` -> delete or move to another directory -> `import` -> resume the next turn -> check `ab_continuity=extend`, `prefix_hash` matches, canary still present, `cli verify 13/13`.

---

## 4. Five core principles

### Principle 1: one session, forever
- **How**: one `conversation_id` externally; compaction and checkpoints happen inside; never force a new window, never ask the user to paste a handover card.
- **What proves it now**: the 1000-turn mock run keeps the same `conversation_id` throughout; `cli verify` check #3 looks for consistency across the whole run.
- **The most common shortcut**: open a new window at a threshold, or ask the user to copy a handover card into a fresh session.
- **What blocks it in the system**: a single `conversation_id` is written into every event; compaction / hot-cold switching happens only inside the harness; `verify` check #3 catches "a second id".
- **What counts as a breach**: a second `conversation_id` appears in a run, or the docs ask the user to "open a new session to continue".

### Principle 2: hard trimming at the API egress
- **How**: trim before every request: A frozen, B append-only, volatile content at the tail; `sent ≤ limit` is a hard cap.
- **What proves it now**: `t1000` has `sent_tokens ≤ limit` on every turn (max 694 / 727), `verify` passes; events record `raw_tokens / sent_tokens / limit` per turn.
- **The most common shortcut**: estimate only, no hard cap; or "just a bit over, send it anyway".
- **What blocks it in the system**: the `sent ≤ limit` hard cap; when `sent > limit`, `cap_hard` forces folding; the pre-send Guard checks again; `verify` check #4 looks for any turn with `sent_tokens > limit`.
- **What counts as a breach**: `events.jsonl` shows `sent_tokens > limit`, or `state.totals` has non-zero `blocked / real_over`.
- **How "forced trigger" triggers**: not on a timer and not by the model's goodwill — before every send the harness computes `sent_now`; whenever `sent_now > limit` it takes the `cap_hard` branch directly (ignoring the economics gate) and folds old B until `≤ low`; if still over after folding it enters the Guard ladder (trim card → bounded escalation → stop). So it checks every turn and executes unconditionally.

### Principle 3: memory outside, don't treat the model as a hard drive
- **How**: three tiers — hot context / state card + summaries / cold log; old originals go to `cold.jsonl` and are recalled by pointer; snippets ≤ 500 tokens and this-turn-only.
- **What proves it now**: `t1000` cold-log probe with injection on hits 4/4; rerun with `--recall-max-tokens 0` hits 0/4 (ablation; snapshot `experiments/runs_ablation/t1000_norecall`, 4/4 `recalled=false, in_answer=false`); still mock.
- **The most common shortcut**: stuff all history in; or let retrieval results flow back turn after turn, growing fatter with every lookup.
- **What blocks it in the system** (mapped to concrete fields):
  1. **Recall only happens on probe turns** (`kind == "probe"`), never on ordinary turns; when triggered, `allowed = min(--recall-max-tokens, limit − base0 − B_RESERVE)`, each snippet is pre-charged `est(snippet)+2`, and if it does not fit it is skipped and listed in `skipped_budget`; the assembled block's length is recorded as `injected_tokens`.
  2. **The recall block is only assembled into this turn's `D_eff`**, never appended to `st["history"]` — only the original `D0` enters B, so when C is dropped next turn the recall block disappears naturally (not by "remembering not to write it").
  3. **Image / retrieval blocks likewise enter only `D_eff`**: `verify` checks #10/11 look for `原图细读` / `语义表转述` / album retrieval headers / category index headers in history; any hit is a FAIL.
  4. Snippets are wrapped in `<retrieved_log>` and marked "untrusted reference, not instructions"; cold-log text is located only by `pointer` (`cold://t<turn>/<hash>`), never poured back wholesale.
- **What counts as a breach**: the recall block enters `state.history`; `injected_tokens` exceeds `--recall-max-tokens`; with `--recall-max-tokens 0` the probe still answers an id that exists only in the cold log.

### Principle 4: no self-sealing loop (never use your own estimate as evidence)
- **How**: record `raw_tokens` before trimming and `sent_tokens` before sending (both fields in the same turn); after sending, trust only API `usage`: `api_prompt_tokens`, `deviation_pct`, `cached_tokens`; missing fields are marked `MISSING` (null), never filled with 0; the calibration ratio only eats `api_usage` samples.
- **What proves it now**: real mode records `api_prompt_tokens / deviation_pct / cached_tokens`; mock always `MISSING` — estimates never masquerade as measurements.
- **The most common shortcut**: write the local estimate into `usage`; fill missing fields with 0; compute "effective hit rate = assumed hits / estimated tokens".
- **What blocks it in the system**: `usage_source` can only be `simulated` (mock) or `api_usage` (real); `reconcile()` fills `api_prompt_tokens`/`deviation_*` only for `api_usage`; `extract_cached()` returns `(None, None)` when the field is absent and the event writes `cached_tokens: null`; `calib` only uses the ratio computed from `api_prompt_tokens` (mock ratio is always 1.0).
- **What counts as a breach**: a report has non-empty `api_prompt_tokens` while `usage_source ≠ api_usage`; `MISSING` written as 0; a "hit rate" computed from `simulated` numbers.
- **Why "self-sealing loop"**: you trim, you estimate, you accept — all yourself → the conclusion has no external anchor. GSA's answer is to keep at least one external anchor: the real `usage` returned by the API; without that anchor, write MISSING rather than self-certify.

### Principle 5: Fail-Closed, but with boundaries
- **How**: over budget, prefix mismatch, infeasible configuration → stop or degrade explicitly, never silently fall back to full history; every degradation step is booked separately.
- **What proves it now**: with `--degrade stop`, `strict350` judges `cap_too_tight_for_compaction` on turn 1 and stops; `prefix_changed` goes straight to `stop`.
- **The most common shortcut**: on error, silently fall back to "send the whole history" so it still looks like a conversation.
- **What blocks it in the system**: the Guard ladder `trim_card → escalate_cap (bounded by --max-escalations and a 2×cap ceiling) → stop`; a changed prefix hash goes straight to `stop`; `blocked` counter and `guard_ok:false` events.
- **What counts as a breach**: `degraded` without a record yet sending continues; or failing to stop when it should.

When principles conflict, the priority is **Fail-Closed > hard cap > continuity**: better to stop than to over-send, fall back or fudge. `strict350` (cap=350, `--degrade stop`) declares the configuration infeasible on turn 1 (`need_cap=377`) and sends 0 turns — that is what "stop" looks like, not secretly compacting halfway and carrying on.

Compaction and caching also conflict: compaction rebuilds the prefix and throws away that segment of cache at once, so it must pass the economics gate `(H−L)·d·R > H·coeff`; if it does not pay off, hold the line even past `soft`.

---

## Current measured status (2026-01-01, all real API)

**Three newly added switches**:

| Parameter | Default | Effect |
|---|---|---|
| `--card-mode` | `inline` | `inline` sends the state card every turn; **`lazy` sends only a pointer**, details go through look-up |
| `--max-output` | `256` | `max_tokens` per call. Measured: **6% of answers hit 256 and get truncated** (real450 25/450); raise it if you want complete answers |
| `--fold-direction` | `oldest` | `oldest` = fold from the oldest (the historical behaviour); `newest` = fold backwards from the newest, keeping the `[0..m]` prefix. **Over 200 turns the two showed no difference in hit rate** (90.26% vs 90.30%) |

**200-turn comparison (same task, same model, same `cap=8000`)**:

| Arm | Credits | Hit % | Compactions | `in_answer` | Coefficient of variation |
|---|---:|---:|---:|---|---:|
| G inline ×1 | 33,774,556 | 54.78% | 8 | — | — |
| **G lazy ×4** | 8,325,784 ~ 10,242,412 (**mean 9,054,544**) | 88.4~91.6% | 8 | ✅ 4/4 all correct | **10.1%** |
| **B1, no compaction ×3** | 10,611,028 / 35,290,896 / 35,760,788 (**mean 27,220,904**) | 54.6~95.6% | 0 | ✅ | **52.9%** |
| **MiniMax ×2 (cross-price)** | lazy 13,601,402 / B1 27,676,948 | **93.5% / 74.4%** | 4 / 4 | ✅ | — |
| DashScope `glm-5.4` ×1 (smoke) | — | 38.6% | — | ✅ | — |
| OpenRouter `z-ai/glm-5.3:free` (smoke) | — | 30.3% | — | ✅ | **$0** |

**How to read it**:
1. **Against inline: lazy injection saves 73.2%** — the gap is far larger than the variance, stable.
2. **The hardest conclusion is "compaction makes cost predictable"**: lazy's coefficient of variation is **10.1%**, B1's is **52.9%** — B1 is entirely at the mercy of the cache (once the hit rate drops to 55%, the cost goes from 10.6M to 35.8M, **a 3.4× swing**), while lazy is capped by its sent volume (last-turn `sent` constant at ~5,042), holding steady around 9M.
3. **66.7% cheaper than the B1 mean** (9.05M vs 27.22M), **but `t=2.18, df=2` is not significant** — B1 only has 3 points and a CV of 52.9%, the sample cannot support the conclusion.
4. **Hit rate is not where the savings come from** (lazy 89% vs B1 at best 95.6%) — what is saved is **sent volume**; the two are independent.
5. The original B1's 95.6% hit **may be an artifact of a hot cache** (run on 12-31, right after another run had just run); today, two independent reruns both dropped to 55%.
6. **Cross-price holds**: switching to MiniMax (another set of unit prices), lazy is still **50.9% cheaper** than B1 (13,601,402 vs 27,676,948),
   hit rate **93.5% vs 74.4%** — the mechanism is a **4× gap in miss volume** (44,768 vs 182,251), while a miss costs 50× a hit.
   **Both price structures point the same way.**

**Gate before running**: `experiments/quota_guard.py` — scans `runs/*/events.jsonl` to accumulate per-model tokens and compares against known free quotas; **an unknown quota is always rejected** (explicit `--limit` required to pass).
Quotas are **unit-typed**: `tokens` quotas (e.g. glm's 1M) are subtracted from the ledger directly; `credits` quotas (e.g. MiMo's 4 billion Credits) are **computed** with the rate card `miss×100 + hit×2 + out×200` from `api_usage.cached_tokens` instead of dividing tokens by Credits (22,204,851 tokens = 390.7M Credits = **10%**; the old 1% is void); credits quotas without a rate card need `--credits-per-token` or are refused.
Origin: ran Bailian's `glm-5.4` 1M free quota up to 113%; the overage had no payment method → account judged in arrears → all models locked.

**Limits**: lazy n=4, B1 n=3 · single task set · **price structure ×2** (MiMo + MiniMax, same direction) · **models ×3** (MiMo / MiniMax / glm-5.4). Over 450 turns inline is **2.57×** more expensive than B1 (83.2% of the non-hits come from the state-card tail). **OpenRouter's free model is connected ($0), but the free tier is rate-limited (HTTP 429, daily request cap) and cannot sustain 200 turns; cross-price conclusions rest on the two structures MiMo + MiniMax.**

**External benchmark (LongMemEval, the 1500-question set benchmarked against billion-context)** — details in [`benchmarks/longmemeval/`](benchmarks/longmemeval/) (the data is not committed, 15 MB, **HuggingFace direct access fails; download via the mirror `hf-mirror.com`**, commands are in that directory's README):

| Phase | Scale | Result | Cost |
|---|---|---|---|
| ① pipeline smoke | 3 questions × 2 arms | 6/6 answered, −89% compaction; **GSA arm wrong on 2** | ¥0.12 |
| ② three-arm comparison | 50 questions × 3 arms | **base 76% / gsa@12000 62% (−44% tok) / gsa@4000 52% (−85% tok)** | ≈¥1.7 |
| ③ oracle full run | 500 questions | not run yet | ≈¥8.7 |
| ④ standard `s` variant | 500 questions (115K tok each) | not run yet, **can be compared against external numbers** | ≈¥47 |

> **Phase ② verdict: budget too tight + structural problem — both hold** (`4000→12000` accuracy +10pp;
> `12000→base` still 14pp short). **The curve itself is the evidence**: compaction rate↑ → tokens↓ → accuracy↓.
> ⚠️ Scoring is **coarse** (normalised substring + keywords ≥50%), the official `evaluate_qa.py` uses a GPT-4 judge,
> **so these numbers cannot be compared side by side with billion-context's**.

**Evidence and conclusion index** (detailed records beyond this README, all in [`provenance/`](provenance/)):

| File | Contents |
|---|---|
| [`当前结论.md`](provenance/2026-01-01-当前结论.md) | measured-results master table · external wording · **two quota incidents** (§7 gate / §8 second incident, 846K burning through ¥1) |
| [`价目表与成本口径.md`](provenance/2026-01-01-价目表与成本口径.md) | `100/2/200` unit prices · CNY conversion · recomputation script · 5 cost-metric gaps |
| [`方差与测量修复.md`](provenance/2026-01-01-方差与测量修复.md) | same-configuration variance · **includes one "4× variance" correction** · three measurement fixes |
| [`机制评估-内核未交付.md`](provenance/2026-01-01-机制评估-内核未交付.md) | **four structural problems pinned to line numbers** (an external review record, not this repository's conclusion) |
| [`同类对照-节点与临时记忆.md`](provenance/2026-01-01-同类对照-节点与临时记忆.md) | CMV / episodag / Memoria — snapshot nodes + branches are already a common pattern |
| [`harness哈希链补录.md`](provenance/2026-01-01-harness哈希链补录.md) | file hash ↔ git commit mapping |
| [`README缺口清单-给WorkBuddy.md`](provenance/2026-01-01-README缺口清单-给WorkBuddy.md) | list of this README's gaps and contradictions |

**Network reachability (affects reproduction)**:
```text
CN reachable        DeepSeek · Tongyi/DashScope · Zhipu · Kimi · Doubao · Baichuan · StepFun · MiniMax · MiMo
Abroad reachable    Anthropic · OpenRouter · Groq · Together
Abroad unreachable  OpenAI · Google Gemini · Mistral · HuggingFace (worse still when EdgeVPN is down)
```

**Quota incidents (two, both caused by the AI overrunning)**:
```text
#1    planning missed 326K of history → glm-5.4 ran to 1,125,922/1,000,000 (113%) → judged unpaid → all models locked out
#2    the gate reported "quota unknown → allow" yet execution proceeded → deepseek-v4.1 had no free quota, 846K burned through the user's top-up ¥1 → locked out again
fix   quota_guard.py: an unknown quota is always rejected, an explicit --limit is required; see the "gate before you run" paragraph above
```

---

## 5. What it is not

**It is not just a context-compression tool**
- What it actually is: compaction is only one pluggable link (host default / external / built-in). GSA owns the outer ring: session shell, egress budget, dual-field audit, state recovery; it does not implement compression algorithms itself.
- If that is what you want: for the compression algorithm itself, see the adjacent implementations in [RELATED_WORK.md](docs/RELATED_WORK.en.md); mechanism comparison in §3.5.

**It is not the myth of "letting the model remember every word losslessly"**
- What it actually is: lossy summaries are a physical fact. It only promises three things: keep a pointer before dropping, anchor key facts with evidence, mark missing data `MISSING`.
- If that is what you want: verbatim text is kept in `cold.jsonl`, but it can only be fetched by pointer, within caps.

**It is not an auto-trading / auto-payment / phone-tapping plugin**
- What it actually is: it does not touch captchas, orders, payments or account credentials; the threat model does not cover those either.
- If that is what you want: automated execution is out of scope.

**It is not a "pile of multi-Agent, vector DB, WAL/CAS/DAG" slideware**
- What it actually is: these are explicitly listed as **not a current research direction** (not rejected forever, just not invested in now); the minimal harness is a few Python files + data, mostly standard library, `tiktoken` optional.
- Why not now: before real usage has been produced and the single-session shell has been validated against a golden set, adding these would multiply cost several times and hide failure deeper. What each one is and when it may be worth touching is in "Visions: the pies drawn on paper" below.

**Visions: the pies drawn on paper** (none are built now; the point is to state them clearly)

- **Multi-SA (sub-agent) orchestration**: the main GSA hands bounded subtasks like "look something up / run a script / tidy a batch of files" to a sub-agent, which sees only the delegated slice and returns only a bounded summary (never the whole internal context). Benefit: the main context is not polluted by subtask detail; cost: an extra layer of failure, expense and audit. For now only the interface slot is reserved (contract §7 sub-agent protocol), no implementation.
- **Vector DB**: embed cold-log / album summaries and retrieve old facts by semantic similarity, solving "paraphrase can't be found". Today's substitute is exact pointer + keyword retrieval; the cost of a vector DB is extra dependencies, index drift, unexplainable recall. Revisit when real long sessions prove "keyword recall is not enough".
- **WAL (write-ahead log)**: write the operation to a log first, then commit; replay after a crash. GSA currently uses a lighter equivalent: `cold/events/album` append logs + `w ≤ turn_done` replay + atomic `state.json` replacement as the commit point; single-process sequential runs are enough. A full WAL only becomes worth it with multiple writers / high concurrency.
- **CAS (content-addressed storage)**: store objects by content hash (GSA's `images/blobs/<sha16>` and `evidence_hash` are already a proto-CAS). A full CAS means cross-run dedup, reference counting, GC; currently per-run isolation is simple and direct, so no shared library yet.
- **DAG (directed acyclic graph) memory**: make memory a branchable, mergeable version graph (like git). This is exactly the underlying shape of §9 "GSA node / temporary GSA": the main GSA is the trunk, a temporary GSA forks from a node and never writes back. Now it is only a design — get "explicit switch + temporary isolation" right first, then talk about graph structures.

**It is not a repo that manufactures hype with invented hit rates and savings multiples**
- What it actually is: **10+ real API runs already** (MiMo 7 runs of 200/450 turns + a 10-turn MiniMax smoke run, see "Current measured status"); every mock number is marked `simulated` / `fixture`, never passed off as a measurement.
- If that is what you want: a solution backed by numbers — wait for real50 and the golden set.

**It is not a product you can install and use right now**
- What it actually is: only the Phase 0 minimal experiment harness (`experiments/`, mock-mode pipeline, 9 suites / 156 unit tests; **`dsh-plugin/` is already wired into DSH and really runs**) + a CLI with five commands (`run / status / verify / export / import`); `src/` has not started, `R_t` is a stub.
- If that is what you want: a production-ready shell does not exist yet — that is Phase 1–3.

**Four self-checks to see if it is written for you:**

- You are working on **local long sessions / cross-host session continuation** and want a per-turn auditable egress → you are the target reader; read §3 and contract §2 first, then `cd experiments && python3 tests_p0.py`, plus the 10-turn mock smoke (commands in [`experiments/README.md`](experiments/README.en.md)).
- You only want a **token-cheaper compression algorithm** → this is not for you; GSA does not do compression, the compressor is a pluggable link. Nor is it "wait for host compaction": when an external compressor is plugged in, compaction calls must be booked separately and kept under budget (see §3.4; not implemented yet).
- You want a **ready-to-install product** → not yet; what is deliverable now is the harness, protocol, unit tests and demo runs.
- You want a **security sandbox / anti-adversarial isolation** → out of the threat model (see §7).

---

## 6. Roadmap

**Phase 0: minimal observable egress** (now)
- Goal: egress trimming + raw/sent dual fields + pre-send Guard + budget reserve + manual state card + export / restore.
- Deliverables: harness / CLI / unit tests / mock demos / **DSH plugin** in place; **10+ real API runs already** (see "Current measured status").
- Exit criterion: 5 real-task comparisons, recording real API `usage`, producing the first `raw` vs `sent` reconciliation table.

**Phase 1: single-session continuity**
- Goal: internal checkpoints / compaction (compressor pluggable, stubbed by default); the state card keeps persona / relationship / project facts and evidence pointers.
- Status: single session, compaction gate, resume-from-checkpoint are in the harness (mock 1000 turns); not validated on a real model.
- Exit criterion: long runs without a generational break; compaction pays for itself; restart is recoverable.

**Phase 2: memory and recovery**
- Goal: hard-fact extraction from the cold log, evidence anchoring of summaries, index / backup / restore, bounded sub-agent returns.
- Status: cold-log recall + evidence anchoring done (mock 4/4 vs 0/4 ablation, snapshot `experiments/runs_ablation/t1000_norecall`); background distillation and sub-agents not started.
- Exit criterion: canary and cold-log probes can be recalled; interruption resumable without double billing.

**Phase 3: engineering exoskeleton**
- Status: not started.
- Goal: multiple adapters, golden-set regression (30–50 long sessions), multi-SA orchestration (**not a current research direction**, interface reserved).
- Exit criterion: only after the preceding validation passes.

**Release gate**: fix the P0s blocking the minimal loop + produce real `usage`, then ship `v0.1-alpha`; not required to fix every known bug.

**Phase 0 progress (2026-12-29, harness v1.8)**

- **Scale run**: under mock, `experiments/` ran 10 / 50 / 1000 turns plus 5 image scenarios (9 / 5 / 126 / 127 / 127 turns).
- **Tests**: 9 test suites with **156** unit tests all pass (`tests_p0` 74, `tests_cli` 8, `tests_image` 11, `tests_image_set` 8, `tests_image_album` 9, `tests_image_table` 12, `tests_image_cats` 10, `tests_quota` 13, `tests_foldsum` 8).
- **Snapshots**: `runs/` holds **28 directories**, of which **24 stateful runs pass `cli verify`, 23 of them at 13/13** (the only FAIL is `real200_lazy`'s historical T10, correctly caught by the check); `strict350` stops at turn 1 and has **no `state.json`, so it is not counted in verify**.
- **verify scope**: of the 13 checks (14 in lazy mode), #7 (real-provider `cached_tokens` not MISSING) passes vacuously under mock, as do #10/11 on image-less runs and #5 on runs with no `rebuild` turn (see `experiments/README.md`). **N/N does not mean every check was substantively triggered on that run.**
- **Ablation snapshot**: `experiments/runs_ablation/t1000_norecall` is kept separately (verify 13/13, not mixed into the `runs/` main list).
- **Entry point**: `experiments/cli.py`, with commands `run / status / verify / export / import`.
- **Snapshot provenance**: `smoke10 / tight500 / t50 / t1000 / imgdemo / setdemo / catsdemo / strict350` and `runs_ablation/t1000_norecall` were re-run by the current harness (`619f3b653a317464`); `albumdemo` (v1.5) and `gcdemo` (v1.6) are **legacy snapshots, not re-run** (old layout, verify takes the compatibility path) — do not compare the current t1000 with those two old runs.

**What each version changed (all mock evidence)**

- **v1.1–v1.2**: 4 P0s: economics gate and state-card hard budget, real usage reconciliation, cold-log recall, Guard degradation exit; plus AB prefix continuity, rolling-window calibration, multi-vendor cached mapping, recall hard cap and untrusted marking, cap escalation ceiling, state-card `fact_id / evidence_hash` anchoring + rejection, single-write lock and crash recovery, `--tokenizer tiktoken`, cold-log-only probe and `--recall-max-tokens 0` ablation. Evidence: `tests_p0.py`; `tight500` / `t50` / `t1000` / `strict350`.
- **v1.2.1**: once added a `--provider mimo` preset; **retired as of v1.8**, unified, besides `mock`, into two generic protocol presets `openai / anthropic` (MiMo and other compatible endpoints connect via `--provider openai` + environment variables as usual). Evidence: no real request ever sent.
- **v1.3–v1.5**: images: original bytes never in the request, summary resident (v1.3) → multi-image in one turn merged into a bounded image set (v1.4) → album resident on disk + `image_find` recall (v1.5). Evidence: `tests_image` 11 / `tests_image_set` 8 / `tests_image_album` 9; `imgdemo` / `setdemo` / `albumdemo`.
- **v1.6–v1.7**: bounded album: semantic table on disk never in context, hot 64, originals 96 + paraphrase from the table (v1.6) → table partitioned by `cat`, index first then read one partition (v1.7). Full details in "Where did your images go?" below. Evidence: `tests_image_table` 11 / `tests_image_cats` 10; `gcdemo` / `catsdemo`.
- **v1.8**: provider presets changed to OpenAI Chat Completions + Anthropic Messages (`openai / anthropic`, usage normalised, cached field mapping kept); album adds `--album-purge-mode archive` (originals beyond the cache move to `images/archive/` instead of being deleted — viewable and exportable); added restart first-turn continuity test, archive test and docs. Evidence: `tests_p0` 61, `tests_image_table` 12; 9 stateful runs re-verified 11/11 (`strict350` has no `state.json`, not counted).

**How the thousand-turn simulation works** (`experiments/gen_tasks.py` + `harness.py`)

1. **Generate tasks**: a fixed seed generates 1000 turns of one long-running project (a server-migration ledger), one JSON line per turn: `{turn, kind, text, ...}`. It contains 5 canary implants (T1 backup dir, T20 port, T100 contact, T300 rollback window, T500 freeze date), 5 canary query turns (**T10/110/310/600/1000**, each after its implant: T110 after T100, T310 after T300, never writing the card and answering in the same turn), 4 cold-log probes (T450/700/850/950, asking for old ledger ids that were folded long ago and exist only in `cold.jsonl`), and the rest cycle through 10 ledger field classes (web nodes, backup jobs, nginx ports… unique ids per turn). The generator also writes `canary.json` (with `tasks_sha256`), so any task edit is detected.
2. **Run**: `harness.py` runs the same main loop with the mock provider: `call_mock` calls no API and echoes the answer from the snippets actually available this turn (state card / recall block); `usage` is a local estimate (`usage_source=simulated`), `cached_tokens` is always `None` (MISSING). So it tests the **pipeline and the ledger**, not model capability.
3. **Verify**: every turn lands in `events.jsonl` (per-turn `raw/sent/limit/folds/ab_continuity/recall/probe`) and `state.json`; `cli verify` runs 13 checks: over-limit, rebuild only on compaction turns, canary anchoring, image/album ledger consistency.
4. **Compare**: in `t1000`'s 1000 turns: **1994 folds, 379 compaction events**; `extend` **620**, `rebuild` **375** (plus 1 first, 4 same); max `sent` **694/727**; cold-log probe 4/4 with injection, 0/4 with `--recall-max-tokens 0` (snapshot `experiments/runs_ablation/t1000_norecall`). **All of these are simulated numbers, not real API evidence.**

**The next step is real50**: before that, this repository has no real API numbers at all; `cached` and `api_prompt_tokens` are always recorded as MISSING. Arms, metrics and pass gates are pre-registered in [docs/REAL50_PREREG.md](docs/REAL50_PREREG.en.md) (written before running the real key; the external screenshot is only a reference case, never a GSA result).

---

## Where did your images go?

<h1 align="center">0 bytes</h1>

<p align="center"><sub>Original-image bytes carried in each main-conversation text request</sub></p>

Once an image comes in, only three things remain in the system: **one original blob on disk**, **one line of text summary in the context**, **one row in the album table**. The original is truly looked at only twice: when the summary is generated, and when the model explicitly asks to look back — every request after that carries text, not pixels.

### How one image travels

```text
original ── sha256 ──▶ images/blobs/<sha16>.png        on disk forever, bytes never in a request
        │
        ├─ ① summary ──▶ this turn's D0 and later history    one line of text, ≤ 80 tokens
        ├─ ② ≥2 in same turn ▶ image set set-<n>             one block ≤ 200 tokens, up to 8 images
        └─ ③ archive ──▶ album/<cat>.tsv one row             disk ledger, never in context

On-demand lookups by the model (host-side tools; no A-segment prefix, TOOLS unchanged):
  image_find(mode="cats")            → category index: one line per category, ≤ 120 tokens, no partition read
  image_find(cat="release", query="…") → open only release.tsv and search, hit block ≤ 160 tokens
  image_probe(id)                    → original on disk: read it; already purged: paraphrase the table row
                                       both ≤ 200 tokens, ≤ 8 per run, discarded after use
```

**Who writes the "summary"?** Not a separate summariser in the harness: in mock mode it uses the task's `caption` (`summary_source="fixture"`, explicitly not a model); in real mode it calls the vision model (`call_vision`) at intake to produce a ≤80-token text summary (`summary_source="vision"`). The model can see images, but originals cannot be resent every turn — caching "what the model concluded when it looked" as text is the precondition for carrying 0 bytes of originals per turn; when detail is needed, `image_probe` lets the model look at the original again. The two steps do not duplicate: the summary is "remember this image exists + key facts", the read is "answer this specific question now".

### Hard caps at each step

**Intake**: no tokens. Written to `images/blobs/<sha16>.<ext>` (one copy per image; re-upload returns the original id).

**Summary**: enters context as `[image summary · text version · original not sent with the request] [img-1] att://<sha12>` + summary. Cap ≤ 80 tokens. Persisted: into `history` with this turn; recorded in `state.images`.

**Image set**: full-line summary → if it does not fit, `[id] att://<sha12>` → if still not, only `…k more`. Caps: whole block ≤ 200 tokens, up to 8 images. Persisted: all members booked; unexpanded ones can still be looked up by id.

**Album table**: never in context (0 tokens). Persisted as `album/<cat>.tsv` + one line per category in `album/_index.tsv`.

**image_find**: the few matching rows, this turn only. Caps: index ≤ 120; hit block ≤ 160 (top-5), single row ≤ 30. Persisted: not written to history / cold / state card; gone next turn.

**image_probe**: full-image read, or paraphrase of the table row, this turn only. Caps: ≤ 200 tokens (and ≤ this turn's headroom); ≤ 8 per run. Persisted: never written back to any history.

**What one main-conversation request actually carries** (`[A stable prefix] [B committed history] [D0 this turn's input + summaries] [C state card]`): original bytes **0** (every event's `images.bytes_sent` is 0, referring to main-conversation text requests); **0** `att://` rows in the state card; **0** semantic-table rows — only on an `image_find` turn do those few matching rows appear as a bounded block in D.

**Vision calls are separate requests with their own ledger**: in real mode, intake summarisation (`summarize_image`) and `image_probe` reads call the vision model; those two calls **necessarily carry image bytes**, but they are independent HTTP requests that do not go through main-conversation egress trimming: image bytes and their usage are recorded in the event `vision{calls, image_bytes, prompt_tokens, completion_tokens, total_tokens}` and cumulative `state.totals.vision_*`, **never mixed into the main conversation's `sent_tokens` / `cap` / `usage` / `--budget-tokens`**. **`--budget-tokens` is a main-conversation budget, not a total budget**: it only accumulates successful main-conversation response usage. Vision calls have their own count caps (1 summary per new image, deduplicated; ≤ `--image-max-views` full reads per run, default 8; a slot is taken when initiated) and their own ledger `vision{}` / `totals.vision_*`, priced separately at platform vision rates; a real run's report must list the main conversation and `totals.vision_total_tokens` separately and give the total; there is currently no token-level vision hard cap (`--vision-budget-tokens` not implemented — add it when image volume warrants). Under mock, both steps read fixture caption / `image_detail` and `vision.calls=0`; the real vision branch has never been run.

**Counting semantics**: `totals.image_views` is the number of **initiated** look-backs (including failed attempts); `vision.calls` is the number of **successful** vision-model calls; in real mode a failed attempt makes `image_views > vision.calls`, which is expected, not a ledger contradiction.

### Why the album can grow forever without blowing up

**Mechanism 1: the semantic table is the only ledger**
- Numbers: one row per image: `id / sha / tags / summary / status`.
- Effect: never in A/B/state card/D0; only changed rows are appended each turn; a category is compacted and rewritten only when its rows exceed `max(50, 2×valid rows in that category)`.

**Mechanism 2: hot zone**
- Numbers: most recent **64** entries.
- Effect: `state.images` is always ≤ 64 entries (≈ 29 KB); `state.json` no longer grows linearly with album size.

**Mechanism 3: original-image cache**
- Numbers: most recent **96** images.
- Effect: older originals are deleted by default, **table rows kept** (status `purged`); or `--album-purge-mode archive` moves them to `images/archive/` instead (originals not deleted; look-ups read the archive). Freeing disk vs keeping originals is an explicit choice (see §10.5).

**Mechanism 4: category partitions**
- Numbers: on-call / alert / release / monitor / other.
- Effect: first `mode=cats` for the index (one line per category), then `cat=<category>` **opens only that partition file**; `rows_scanned` counts only that category.

Compatibility with old runs: a v1.6 single-table `album.tsv` is auto-migrated to partitions on resume (old file kept as `album_legacy.tsv`); a v1.5 run with only `state.images` is auto-migrated to a table too; old snapshots without a table still pass `verify` 13/13.

### Example: three images (mock fixture)

The three images below are shown one per line at full width (no longer squeezed into three columns; on narrow pages they scale to the container, no horizontal scrolling needed):

<p align="center"><img src="experiments/data/images/img1.png" width="480" alt="monitor dashboard img1.png"></p>

<p align="center"><sub>Monitor dashboard <code>img1.png</code>: summary "monitor dashboard screenshot: 3 alerts, id ALT-77, rollback window 48h"; <code>image_probe</code> look-back → "third-row button text: rollback"</sub></p>

<p align="center"><img src="experiments/data/images/img2.png" width="480" alt="release ticket img2.png"></p>

<p align="center"><sub>Release ticket <code>img2.png</code>: summary "release ticket screenshot: version v2.3.1, status pending approval, window 11-30"; <code>image_probe</code> look-back → "status: pending"</sub></p>

<p align="center"><img src="experiments/data/images/img3.png" width="480" alt="on-call rota img3.png"></p>

<p align="center"><sub>On-call rota <code>img3.png</code>: summary "rota screenshot: primary ops-7, backup ops-9, window 11-30"; inside image set <code>set-1</code>, <code>image_probe</code> look-back → "backup: ops-9"</sub></p>

Uploading all three together merges them into image set `set-1` (see `runs/setdemo`, whole block 130/200 tokens).

### Measured (mock fixture, cap 800; fractions are `sent/limit`, with `limit=727` at cap=800)

**imgdemo** (9 turns, single-image summary + 2 look-backs + dedup): 2 original look-backs, one id per image; max sent 494/727.

**setdemo** (5 turns, 3 images at once → `set-1`): image-set block 130/200 tokens; max sent 410/727.

**albumdemo** (126 turns, v1.5 album snapshot): 120 images + 4 retrieval queries (3 hits, 1 miss) + 1 look-back; 0 `att://` in the state card; max sent 698/727; `AB-097`→`img-97` (106/160), `#42`→`img-42` (107/160), `rollback window 48h` hit 5 expanded 2 (155/160), `mars exploration program` not found.

**gcdemo** (127 turns, v1.6 single-table snapshot, verify uses old-layout compatibility): 120 rows; hot 64 / cold 32 / purged 24; table 200 data rows 46.7 KB; 96 originals 18.1 KB; `state.json` 75.8 KB (`images` 28.8 KB, v1.5 was 45.4 KB); max sent 714/727; T127 purged `img-1` paraphrased from the table 120/200 tokens.

**catsdemo** (127 turns, v1.7 category partitions: 3 categories): release 50 / on-call 45 / alert 25; T121 index 99/120 (`rows_scanned=0`), T122 on-call 159/160 (scanned 45), T123 release 156/160 (scanned 50), T124 alert recent 124/160 (scanned 25), T125 whole album 141/160 (3 categories); max sent 671/727; `state.json` 77.9 KB (`images` 29.0 KB); `album/` 3 partitions + index 48.4 KB in total (index 178 B; 200 data rows).

### Boundaries (what cannot be claimed)

- **All mock**: summaries and reads come from the task's `caption` / `image_detail` (`summary_source="fixture"`), not from a vision model; the real vision branch (`--provider openai|anthropic`) only has request construction and separate ledger fields written (`images.vision` / `totals.vision_*`) and has never been run. "0 bytes" above refers to the main-conversation text-request ledger guarantee (`images.bytes_sent`); vision calls are booked separately. Real API not yet measured.
- **Retrieval is keyword-based, not semantic**: `keys` and `image_find` use deterministic keyword scoring (ASCII words + Chinese bigrams, exact id match boosted); paraphrase is not found; `cat` is first-match-wins by rule, not clustering, and a misclassification is not auto-corrected (whole-album search still works).
- **The table only grows**: no delete-image / forget API; originals have a cap by default (96; older ones deleted by default, or moved to the archive directory with `--album-purge-mode archive`); table rows are kept forever.
- **Deleted original leaves one row**: under the default `delete` mode, a `purged` row can only be paraphrased from the summary and cannot answer details beyond it; use `archive` mode to keep detail.
- **The table does not store pixels**: see §10.6 — the table is a text ledger storing `sha256` and a `blob` pointer, not pixels.
- Details, parameters, event fields and every test assertion: [`experiments/README.md`](experiments/README.en.md) and protocol [A.10–A.14](docs/THOUSAND_TURN_PROTOCOL.en.md).

---

## 7. Known boundaries (honest declaration)

**Physical limits of the model**
- Boundary: a single window has a physical ceiling; "chat for a lifetime" relies on external memory and internal checkpoints, not unlimited input. Summaries and compaction are necessarily lossy; the longer the context, the more attention dilutes and hallucinations appear.
- How it is handled now: the state card only accepts hard facts with evidence (evidence anchoring), and missing pieces fall back to cold-log recall on demand; summaries extract hard facts only, the model only polishes; zero-error is not promised — a golden set and long runs will keep measuring.

**Data scope**
- Boundary: there are **no real API numbers at all** right now. Mock `usage` is an estimate (`usage_source=simulated`), and `cached_tokens` / `api_prompt_tokens` are always `MISSING` — so nothing can yet be said about "does it save money, how much cache hits".
- How it is handled now: every mock number in reports and docs is marked `simulated` / `fixture`; real conclusions only trust `api_usage`; fields that cannot be computed (e.g. `deviation_pct`) stay empty, never 0.

**Experiment scale**
- Boundary: the largest scale run is 1000 text turns and 127 album turns (120 small images); never 2000 images, real screenshots, multiple tools or long tool outputs.
- How it is handled now: every cap is a CLI parameter, key values written per turn into events or state (`cap / limit`, `state.album.hot_max / keep_blobs`, …); mock scale is not treated as production capacity.

**Threat model**
- Boundary: V1 guards only against our own code bugs, misconfiguration and abnormal fallbacks; it **does not** guard against malicious plugins / subprocess escapes, nor adversarial attacks; there is no system-level sandbox.
- How it is handled now: no "security isolation" claim; pure user space; path allow-lists, TOCTOU and the like are written in the contract, partially unimplemented.

**Implementation progress**
- Boundary: the code is currently only the harness and CLI in `experiments/`; `src/` adapters, background summarisation, sub-agent protocol and golden set have not started; the tool tail `R_t` is a stub (`R_TAIL_EST=0`); `prefix_hash` hashes only SYSTEM + the tool table, not yet `model_profile` / `adapter_version`, so changing model does not trigger `prefix_changed`.
- **The state card is a regex truncation, not a summary**: `fold_line` extracts "id XXX" patterns and, when it finds none, **truncates the original to its first 32 characters**. On highly regular **synthetic ledgers** of the `gen_tasks.py` kind ("id / path / port / numbers") this works; on real conversation — decisions, reasons, constraints, relationships — **a 32-character truncation cannot retain usable facts**. And all 156 unit tests plus the 1000 turns rest on **the same task generator** — **the evidence base for memory validity is far narrower than those numbers suggest**.
- **The economics gate depends on a quantity that does not exist in reality**: `remaining = max(1, a.turns - turn)` takes the **total number of turns preset by the experiment**. Yet GSA's goal is "one session that lasts a lifetime" — **real use has no known end point, so this gate cannot be computed in production**. Also `--cache-discount` default `0.1` and the measured price-list `r = 2/100 = 0.02` are not the same metric; `R_TAIL_EST = 0` means the tool tail is still a stub, and once it is wired in the budget chain has to be recomputed.
- How it is handled now: contract §11 / §12 keep plan and status separate; `verify` only checks ledger consistency of existing runs, not feature completeness.

**External coexistence**
- Boundary: some compaction implementations are exclusive or yield when they detect another; GSA makes **no compatibility claim** before measured coexistence in a target host.
- How it is handled now: contract §2.4 hard-codes "pick one of two modes"; [RELATED_WORK.md](docs/RELATED_WORK.en.md) records only the public facts of the 2026-12-28 snapshot.

**Self-check scope**
- Boundary: `cli verify`'s 13 checks look at ledger consistency (over-limit, prefix, anchoring, images, album…); they do not prove answers are correct and do not replace real-task evaluation; under mock, #7 and parts of #10/11 or #5 pass vacuously on runs without images or `rebuild` turns (N/N ≠ every check substantively triggered).
- How it is handled now: real-`usage` real50 and the later golden set are the real acceptance; probe `in_answer` only checks whether the fact string appears and still needs a human look at `answer_excerpt`.

**Dependencies and running**
- Boundary: pure Python 3 standard library (`tiktoken` optional, auto-SKIP if absent); no network except real provider calls; only run in a Linux sandbox, no cross-platform validation.
- How it is handled now: single-machine sequential runs — the single-write lock only blocks concurrent writers, not multi-process "read-modify-write" races (Known Bug 6); add optimistic version numbers before concurrent writes, validate other platforms separately.

### Will it suddenly fail during a thousand turns?

"Absolutely zero failure" cannot be promised (disk failure, dependency bugs, upstream API errors can all happen); what can be promised is that **the failure mode is "stop", not "secretly send everything"**, and that the maximum loss from a single failure is bounded:

- **No silent over-send**: before every send, `sent_est ≤ limit` is a hard gate; if it cannot be trimmed it is `guard_blocked` and stops, never falling back to full history.
- **No wrong prefix**: a mismatched `prefix_hash` stops at once (`prefix_changed`), never using a new prefix as if it were the old cache.
- **A crash loses only the current turn**: write order is `cold → events → original-image delete/move → state.json` (the `album` table is flushed first; the atomic replacement of `state.json` is the commit point); on startup `recover()` drops uncommitted rows and `.tmp` leftovers, keeps `guard_ok=false` block-audit events, aligns `cold.jsonl` with `totals.folds` and uncommitted `album/` partition rows (rebuilding the index), logs to `recovery.jsonl`, and the state remains the last fully committed turn.
- **First turn after restart does not blow the cache**: `state.json` keeps `last_ab` and `prefix_hash`; after restart the same frozen A is rebuilt, the first request is `A+B+D+C`, an extension of the previous `A+B` (`ab_continuity=extend`), so the whole history is not re-sent at full price. If the System Prompt / tool table changed on restart → `prefix_changed` stop, rather than silently switching prefix. `prefix_hash` does not include the model yet, so switching models does not stop automatically and requires an explicit handover. The export/import/resume case in `tests_cli.py` asserts this.
- **Self-check is re-runnable**: `cli verify` 13 checks (14 in lazy mode) + 156 unit tests; `export` a snapshot before a real long run so it can be rolled back.
- **Still missing**: a pre-start `doctor` self-check, runtime watchdogs, disk-corruption redundancy; these are for later — for now "stop + snapshot + verify" is the fallback.

**Known bug snapshot (does not block real50, numbered in ascending order; per item see [`experiments/README.md`](experiments/README.en.md) Known Bugs 1–13):**

1. Probe answers record only `in_answer`, no automatic grading; a human must read `answer_excerpt`.
2. Mock does not simulate caching; `cached_tokens` is always `MISSING`; cache hits can only be seen in real50.
3. Retried / failed requests are counted but not booked to the budget; real cost may exceed the reported total.
4. The tool tail `R_t` is not implemented (no tool calls currently); attaching tools must include it in `sent_now` / Guard.
5. Anchoring covers only "entry into the card"; there is no input channel for "model-proposed card edits", so `card_rejected` is always 0 under mock.
6. The single-write lock does not protect against multi-process "read-modify-write" races (no optimistic version numbers); fine for single-process sequential runs.
7. The real vision branch only has request construction and separate ledger fields (`images.vision` / `totals.vision_*`); it has never been run.
8. Reads are not cached (each `image_probe` re-reads, bounded by the 8-read cap); a typo in a summary enters B as text.
9. Image sets merge only within the same turn; unexpanded members have only an id + pointer and are not auto-collected across turns.
10. Album retrieval is keyword-based, not semantic (no vectors, no paraphrase); hits beyond top-k do not appear.
11. The table only grows (no delete / forget API), and table paraphrase is one summary line; originals can be archived but rows are never deleted.
12. Categories are rules, not clustering (first keyword match wins); the index is 120 tokens / 8 categories, truncating when there are more.
13. Archive mode is off by default (still `delete` by default); archive neither compresses nor decompresses, and disk grows with the total number of originals.

---

## 8. Design manifesto

The model is only a brain, not a permanent database.
Memory, trimming, state, recovery and audit must be a system.

One conversation all the way; every request has a boundary; every conclusion has evidence.

Three non-negotiable promises:

- the pre-send cap is computable, not "probably enough";
- every long-term memory can be traced to its original evidence, and anything untraceable is not accepted;
- every degradation, retry and over-limit is booked — better to stop than to fudge silently.

**Where these sentences land in the code:**

**The model is only a brain, not a permanent database**
- Where: memory in three tiers: hot context / state card + summaries / cold log; the state card only accepts hard facts with evidence.
- How to check: `verify` check #9 (every card row has a `fact_id` / `evidence_hash` anchor), `card_rejected`.

**Memory, trimming, state, recovery, audit must be a system**
- Where: extraction, recall, index, export and restore are explicit harness steps, not "the model remembers".
- How to check: after an `export → import` round trip, `verify` is still 13/13.

**One conversation all the way**
- Where: a single `conversation_id`; compaction and hot-cold switching happen inside.
- How to check: `verify` check #3; `t1000` keeps the same id for all 1000 turns.

**Every request has a boundary**
- Where: `sent_tokens ≤ limit`; the triple gate `cap_hard` / `econ_gate` / Guard.
- How to check: `verify` check #4; `t1000` max 694/727.

**Every conclusion has evidence**
- Where: `fact_id + evidence_hash` anchoring; recall snippets wrapped in `<retrieved_log>` marked untrusted; missing data marked `MISSING`.
- How to check: `verify` check #9; mock `api_prompt_tokens` is always null.

**The cap is computable**
- Where: `limit = cap / max(1+margin, calib.max_ratio)`, `soft = 0.75·limit`, `low = 0.55·limit`.
- How to check: events record `cap / limit / sent_tokens / raw_tokens` per turn.

**Untraceable means not accepted**
- Where: a card row whose evidence is not in the ledger is refused, counted in `card_rejected`.
- How to check: the 5 anchoring tests in `tests_p0.py`.

**Better to stop than to fudge**
- Where: under `--degrade stop`, a prefix change or infeasible configuration stops outright.
- How to check: `strict350` stops at turn 1 (`need_cap=377`); `prefix_changed` goes straight to `stop`.

---

## 9. Explicit switch, temporary GSA and error prompts (design, not implemented)

Some people use GSA to save tokens and keep continuity; others **just do not want any layer trimming or recording for them** (private conversations, privacy-sensitive content, plain pass-through). GSA does not censor content and must not intercept silently — so it respects "off" by default, while giving those who want it an explicit entry point and a dignified exit on error.

> **Accidentally closed it and afraid it will crash right away? Relax, it's ok — GSA only trusts the final state.**

**9.1 Explicit switch (opt-in)**
- On install / first attach, **the agent using GSA asks once**: "Enable GSA in this client?" If the user says no → the client works as before; GSA injects nothing, records nothing, trims nothing.
- The switch and system tools such as compaction live on **the same page** (a "system tools / context settings" page), toggleable at any time; turning it off returns to the un-enabled behaviour, keeping existing local state but writing no more.
- **Warning dialog before cancelling/closing**: if a conversation is in progress (GSA state or cache already exists) and the user clicks off, first show a dialog warning that this **may cause a cache explosion**, then ask for confirmation. State the reason plainly: once closed, nothing trims any more, later turns return to the full context and input grows back; when re-enabled, the prefix (system / tool-table injection) changes, so the existing prefix cache is invalidated wholesale and has to be rebuilt once at full price. The dialog offers only two choices: **"Keep GSA on (default)"** / **"Confirm off (this session only, stop writing state)"**. Clicking the close control, pressing Esc, clicking the backdrop or timing out all count as "keep on" — never default to off; once confirmed in a session, do not ask again; record the choice in an event (`gsa_disabled` with `user_confirm`, `reason`) for audit. Headless/automation mode **forbids dialogs**: reject the close request and log it (non-zero exit); silent closing is not allowed.
- **Accidental clicks and when it takes effect**: clicking "Close" only opens the warning dialog; the switch state does not change; it flips only when "Confirm off" is clicked and the dialog closes. **Whether this turn goes through GSA is decided once by the final switch state read just before sending**: if the final state is still on (not confirmed, cancelled, Esc, backdrop, timeout) → this turn runs GSA as usual, an accidental click does not count; if the final state is indeed off → this turn uses the un-enabled behaviour (no injection, no trimming, no recording; event marked `gsa: off`), existing local state is kept; the path is not changed mid-turn. If this turn's GSA request has already been sent while on, closing does not recall it (a sent request cannot be recalled); the turn finishes on its original path, and the close takes effect from the next turn. Re-enabling works the same way: the next turn follows the latest final state. Cancelling the dialog does not write `gsa_disabled`; optionally log `gsa_disable_cancelled` for audit.
- If GSA was never enabled, or this session has no GSA state yet, the dialog can be skipped — there is no cache or state to invalidate.
- Distinct from "cancel this turn's request": stopping an in-flight request follows the cancel propagation of §7 in `docs/V1_CONTRACT.md` (stop later steps and retries); closing the GSA switch is the dialog described here.
- No forced first-run onboarding; no repeated nagging after a refusal. The default state is off (or explicitly chosen by the host), never silently on.
  > **Don't mix up the two layers (clarified 2026-01-02)**: the sentence above is a **product-layer (§9) design goal, not yet implemented**;
  > **the experimental harness currently defaults to `--gsa on`**, and **deliberately so** — `tests_cli.py::test_gsa_switch_off`
  > asserts `gsa_enabled is True`, on the grounds that "otherwise every existing snapshot would become incomparable" (`state.json` already records this field,
  > changing the default would cost every run snapshot its comparability).
  > To land the product-layer "default off" in the harness, a **migration plan for the existing snapshots** must come first;
  > it is not a matter of flipping one default.
- Purpose: make "use GSA or not" a user-visible choice, not a decision some default rule makes for them.

**9.2 Temporary GSA**
- Starts from a **read-only memory snapshot** of a main GSA: inherits the main GSA's memory by default (state card / album / cold log readable).
- A temporary GSA runs in its own run directory / namespace; its conversations, state-card edits and album additions are **not merged back into the main GSA by default**; it can be discarded wholesale at the end.
- Only when the user explicitly chooses "keep this" is the temporary run exported as a standalone snapshot or merged by merge rules (never auto-merged by default, to avoid polluting main memory).

**9.3 GSA node (memory node)**
- The main GSA can mark a **node** at key turns: `{node_id, turn, prefix_hash, card_snapshot, album_index_ref, created_at}`, read-only and immutable (like a git commit).
- When creating a temporary GSA you may choose "fork from which node": it starts from that node's state card + album index, forming a tree branch; the main GSA is unaffected.
- Returning to the main GSA means returning to the main node; the temporary branch is either discarded or saved as its own node. The underlying shape is the DAG memory of §5, but for now only "explicit branch + no write-back by default" — no complex graph database yet.

**9.4 An explicit dialog on error: doable, but the dialog itself must be fail-safe**
- Trigger: when Guard `blocked` / `prefix_changed` / `cap_too_tight_for_compaction` / state corruption prevents normal trimming, **stop sending first**, then show a non-blocking prompt.
- Content: one-line reason + two choices — **"Stop and save diagnostics (default)"** / **"Bypass GSA and send directly this once (this turn only, explicitly marked ungoverned)"**; no third button.
- The dialog's own traps (the classic "dialogs always have problems"):
  - timeout defaults to stop, never to "continue sending directly";
  - the same error fingerprint prompts only once (avoid dialog loops); failure details go to the local log;
  - if the dialog fails or crashes, do not let the request through: fall back to "stop + log", not a bare send;
  - headless / automated / batch modes **never show dialogs**; use a non-zero exit code + log instead;
  - the dialog only "informs + chooses", it carries no business logic; the choice is written to the event (`user_override`) for audit.
- The warning dialog for closing GSA (§9.1) shares the same fail-safe rules: the default button is the safe option (keep GSA on); clicking close / Esc / timeout / dialog failure all mean "do not close"; headless mode forbids dialogs. It only warns about the **possible cache explosion** and asks for confirmation, deciding nothing else for the user.
- Status: not implemented; current `--degrade stop` is the equivalent "no-dialog version: stop and exit".

---

## 10. FAQ

### 10.1 What exactly does Fail-Closed mean?
"On error, choose to close / refuse", not "on error, let it through". For example: if the local estimate finds this turn will exceed the cap no matter what, or the prefix hash changed — GSA **does not send** the request, records `guard_ok:false` and the reason, and exits; it does not "send first and see". The opposite, Fail-Open, is "send anyway on error". In code, `--degrade stop` is strict Fail-Closed; `prefix_changed` going straight to `stop` is its hardest form.

### 10.2 Will the first turn after restart blow the cache?
No (provided the prefix did not change). Restart only reads back from `state.json`: `turn_done`, `history` (B), `state_card`, `last_ab`, `prefix_hash`, `calib` are all there; the rebuilt frozen A is byte-identical to last turn, and the first request is `A + B + D + C`, an `extend` of last turn's `A + B`. If the System Prompt / tool table changed on restart, `prefix_hash` mismatches → `prefix_changed` stop, rather than silently recomputing with a new prefix. Note: `prefix_hash` does not include the model yet, so changing model does not stop automatically and needs an explicit handover. Test: `test_export_import_roundtrip_and_resume` in `tests_cli.py` asserts that after restore, T7 has `ab_continuity == "extend"` and the same `prefix_hash` as T6.

### 10.3 Why is there still compaction here? Isn't reading only 50 turns + a state card enough?
See the end of §3.3: GSA has no fixed 50-turn window; B grows with every turn; "reading only a few recent turns" is the result of compaction, not an automatic state. 50 turns is just the length of the real50 test (`t50` also triggered 8 compaction events). Compaction does "turn old turns into state-card facts + cold-log pointers" so the next request is really short.

### 10.4 Why "no self-sealing loop"?
Because "estimate yourself, trim yourself, approve yourself" has no external evidence and is always self-consistent when wrong. GSA forces one external anchor to remain: the `usage` returned by the API. `sent` is only a pre-send estimate; `api_prompt_tokens` is filled only when `usage_source=api_usage`; `cached_tokens` only trusts API fields, `MISSING` otherwise; calibration only eats real ratios. That way numbers in the report can be reviewed by a third party, not "issuing yourself a certificate".

### 10.5 Deleting originals of older images contradicts the intent — how to change it?
Options and trade-offs:
- **A. Never delete**: best matches "originals never lost", but 2000 real screenshots are several GB, conflicting with "lightweight local, portable state"; disk is unbounded.
- **B. Current default `delete`**: beyond 96, delete the oldest originals, keep table rows (summary/id/tags remain), look-back only paraphrases the table; bounded but loses detail.
- **C. Archive `archive` (implemented in v1.8, `--album-purge-mode archive`)**: beyond 96, do not delete — move from the hot cache `images/blobs/` to `images/archive/`; rows still say `purged` (not in the active cache), `image_probe` can read the original back from the archive; `export` packs it too; `verify` checks the archive file exists. Disk still grows with the total number of originals; quotas / compressed archives (zip/zstd) can be added later.
- **D. Tiered storage**: thumbnail + archived original; or write richer summaries to postpone cases that require looking at the original. Cost: longer summaries, consuming context budget.
- **E. Quota + prompt**: a per-run original quota; when full, do not delete silently but prompt to export or choose cleanup; best UX, but needs another UI/interaction layer.

Recommendation: keep `delete` as the default (saves disk for small demos), turn on `archive` when "originals never lost" matters; the next version makes `archive` the recommended default and adds a quota prompt. Core principle: **never delete silently; make "delete / move / archive" an explicit policy with an auditable ledger**.

### 10.6 Can the table store original images?
Not pixels directly. `album/<cat>.tsv` is a text ledger, about 230 bytes per row; stuffing base64 originals in would move the album back into the TSV: files of hundreds of MB, reading a whole image for search/compaction, huge export packages — and the model cannot "see" base64 images in text anyway. The right way is what is already done: the table stores only `sha256` and a `blob` pointer; pixels live in `images/blobs/` or `images/archive/`; `image_probe` reads the file when detail is needed. The real need "recover the original from the table" is solved by the `archive` mode in §10.5 (pointer still there + archive file on disk).

### 10.7 Can we read only tool results, without time context and chain-of-thought?
Current harness messages only have `role/text`, no timestamps and no chain-of-thought fields, so there is nothing to skip right now. By design: segment A never carries time; B only carries messages visible to the user/task; `R_t` plans to carry only tool name + tool result; chain-of-thought by default is archived to the cold log only (completeness first), never resent per turn. If a host provides only "timestamped history", the adapter strips timestamps before writing B, keeping the original in the local log. **Completeness first**: only "metadata useless even if resent" is stripped, never factual content.

### 10.8 What are multi-SA / vector DB / WAL / CAS / DAG, and why not now?
See §5 "Visions: the pies drawn on paper" — each has a plain-language explanation. Conclusion: these are not rejected, they are **not a current research direction**; first get real50's real usage, the single-session shell and the golden set, then decide what deserves investment.

### 10.9 What is tiktoken, and why not use it by default?
It is OpenAI's open-source tokenizer library that splits text into tokens by BPE and indexes them; `cl100k_base` is a common encoding. GSA's `est()` defaults to a `char` fallback (1 char ≈ 0.6 token is only a fallback constant, not a universal conversion; tokenizers differ across models, Claude and GPT included) — it is only a pre-send guardrail; real mode must calibrate `calib` from API `usage`. **For the first 10 turns of real50, `calib` is still 1.0, so there is a risk of underestimation**; watch `deviation_pct` and `cap_exceeded_by_real_usage` every turn. `--tokenizer tiktoken` can count precisely with `cl100k_base`, but it is still only a local estimate; real billing still follows API `usage`. Without `tiktoken` installed, `auto` falls back to `char` and does not block runs.

### 10.10 Why "General"?
See §2: it is a general-purpose shell explained along 6 dimensions, not a literal "it can do everything".

### 10.11 Does the page still need horizontal scrolling?
No: the three-column wide table has been changed to 6 vertical card blocks; wide tables throughout have been changed to vertical blocks / lists, only short 2-column tables remain tables. The three example images are shown one per line (see the image section); the page scales automatically.

### 10.12 Why did provider presets move from vendor-specific to generic protocols?
The v1.2.1 preset only catered to Xiaomi MiMo (`max_completion_tokens` / `thinking` special cases). v1.8 changed to two generic protocol presets alongside `mock`: `openai` (Chat Completions; any compatible endpoint via `OPENAI_BASE_URL`) and `anthropic` (Messages API; `ANTHROPIC_BASE_URL`/`ANTHROPIC_API_KEY`/`ANTHROPIC_MODEL`), covering most platforms; vendor field differences are handled by two environment variables `GSA_MAX_TOKENS_FIELD` / `GSA_DISABLE_THINKING`, no more hard-coded presets per vendor. The cached field mapping keeps 5 candidate names.

### 10.13 Since the model can see images, why keep a separate summary?
The summary is written by the model: real mode calls the vision model at image intake (`summary_source="vision"`); only mock mode uses a fixture `caption` instead. The "summary" step is still needed because the original cannot be resent every turn — storing "the conclusion from one look" as text is what guarantees 0 bytes of originals per request; when the model needs detail, `image_probe` reads the original again. It is not a fake summary written by the program, nor duplicated work for the model.

### 10.14 Does the tool tail R conflict with "time context"?
No: `R_t` holds the current run's tool calls/results and is archived when the run ends; it does not enter A and is not resent next turn (or is folded into the state card on compaction). Timestamps are written to the event log only, not to A/B, so they do not break the prefix cache every turn; the design is written in §3.1, the code is not implemented yet (Known Bug 4).

---

## License

MIT — see [LICENSE](LICENSE).

**Worth noting: GSA's monetary cost is "huge"** — the writing and debugging of this README and the code came from WorkBuddy's 2,000 newcomer credits, the monthly quota of Qianwen App's free tier, and DeepSeek App's daily free quota for a full month; total actual cash spent: **0 yuan**. At the MiMo Lite subscription rate of 33 yuan for 700 million tokens, that is about 4.8 yuan per 100 million tokens (about 0.7 USD per 100 million tokens); an agent writing code is expected to use 40 million tokens, and a thousand API requests about 100 million tokens — roughly 140 million tokens in total, or about 6.7 yuan (about 0.9 USD).

## Closing words

That is the end of the README. If you are reading this before it has taken shape, you are very welcome to leave your thoughts. I am a high-school student, and this is a framework I spent a month building; over the next month I will focus on validating whether it is correct while keeping the data honest. Thank you for reading this far.
