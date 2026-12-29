# V1_CONTRACT — general-super-agent engineering contract

> This document is the single engineering reference for V1 implementation and acceptance. If it conflicts with the README, the latest contract revision before implementation wins.
> All thresholds are configurable; the numbers in this text are defaults/examples, not verified conclusions.
> **Version boundary (2026-12-29)**: the body of this contract covers v1.0–v1.2 (excluding the image/album line). The v1.3–v1.8 image summary / image set / album / category partitions / archive, provider presets (`openai/anthropic`) and egress budget scope are governed by `docs/THOUSAND_TURN_PROTOCOL.md` Appendix A (A.13–A.16) and the image section of `README.md`; this document has not been rewritten to match.

---

## 1. Positioning, threat model and permission boundary

- Positioning: a local/client-side session shell and egress governance layer, serving a single continuous session.
- Runtime boundary: pure user space first; no dependency on Root/Shizuku/accessibility/system proxy/payment accounts.
- V1 threat model:
  - guards against our own code bugs, misconfiguration and abnormal fallbacks;
  - does not guard against malicious plugins/subprocess bypass, nor adversarial attacks;
  - a real hard gateway/network permission layer is left for later, not overstated.
- Data discipline:
  - no hand-edited logs, no mixed model baselines, no window-shopping for samples;
  - every performance/cost/hit-rate conclusion must come with real API `usage` and reproducible scripts;
  - missing data is marked `MISSING`; the model must not fill in numbers.

### 1.1 Non-goals (explicitly not done in V1)

- do not count "defence against malicious bypass" in the threat model (see the V1 threat model above);
- no multi-SA DAG, WAL/CAS framework, capability sandbox, approval chain, heavy vector database.

For the adjacent-implementation snapshot and coexistence boundary see [RELATED_WORK.md](RELATED_WORK.en.md).

---

## 2. Request layout and cache timing

### 2.1 Egress order
```text
[A Canonical Stable Prefix]
  System Prompt + Canonical Tool Schema + prefix_manifest_hash

[B Committed Append-only History]
  legal message sequence of completed runs only

[D_N Current User Input]

[C_N Turn Context / State Card / Retrieved Tail]
  turn-ephemeral, volatile, placed at the tail

[R_t Active Run Tool Tail]
  assistant(tool_call) ↔ tool(tool_result)
  run-ephemeral, kept within the current run
```

### 2.2 Invariants

- Segment A is byte-frozen: tools sorted by name; canonical JSON (sorted keys, no extra whitespace, UTF-8 NFC, fixed numbers/newlines); no timestamps, turn counts, mood, version numbers or other dynamic content.
- prefix_manifest_hash = hash(system_prompt + canonical_tools + model_profile + adapter_version).
- Change of System Prompt/model/adapter → new prefix key, never mixed with the old cache.
- C_N must come after D_N: when C_N is removed next turn, A+B+D_N stays contiguous and cacheable.
- R_t tool calls and results must be paired, append-only, in time order, and never inserted before D_N.
- The client cannot see the vendor's hidden prefix; rawPromptTokens counts only the client-visible part.
- The valid cache boundary is honestly declared only up to D_N (plus the appended part of A/B); never claim a full-sequence hit.

### 2.3 Lifetime and archiving

- turn-ephemeral (C_N): valid only for the current turn, never written back to B; frozen within the run, not refreshed with tool steps.
- run-ephemeral (R_t): kept across the multi-step tool loop to avoid amnesia; archived/compacted when the run ends or after compaction.
- End of turn:
  - no compaction: D_N + R_t appended to B verbatim, append-only;
  - compaction/Compact: one explicit prefix rebuild is allowed; the result is folded into a state card/summary in B, rebuild cost booked separately.
- Unified compaction trigger rule:
  ```text
  should_compact =
    [(window_usage >= soft_threshold_pct)
     OR (remaining_budget < reserved_output + reserved_tool_estimate)]
    AND [(H - L) * cache_discount * R_remaining > H * rebuild_coeff]
  ```
  - The first half is "is the window full"; the second half is the **economics gate**, by the λ criterion: `H` occupancy at trigger, `L` occupancy after compaction, `cache_discount` cached-input price / input price (default 0.1), `R_remaining` estimated turns until the next rebuild (estimated from the mean of the last 50 turns), `rebuild_coeff` 1.2–1.5.
  - If the economics gate is not met, do not compact even when the window has crossed the threshold; the break-even condition is roughly `10H/(H−L)` turns.
  - The old "compact the prefix every 30 turns on a timer" is cancelled.

- Atomic unit and executor of compaction:
  - **Cut position**: the smallest unit is a "complete tool-use pair / one phase"; never cut a tool loop in half; a single oversized tool output is handled separately with "head-tail stub + pointer" (not part of the summary).
  - **Executor**: deterministic extraction first by default, a cheap model only polishes; the main model compacting itself is an optional mode, not the default.
  - **Commit**: summary + archive-range declaration + pointer + hash are committed as **one event**; written to `B` only after Guard passes; rebuild cost booked separately.

### 2.4 Boundary with a host compressor (coexistence / exclusion)

- Egress trimming only affects the current send view (`C_N` / `R_t` and other turn/run-ephemeral content); it does not rewrite committed history in segment `B`.
- The compressor is pluggable: host default, external implementation or GSA's own can all be swapped in; when they coexist GSA owns the session shell / budget / dual-field audit / state export and restore.
- Exclusion facts: some compaction implementations are exclusive; others yield automatically when they detect another compaction implementation running. If GSA rewriting the payload at egress is recognised as a compression proxy and triggers yielding, handle it as "pick one of two modes", without claiming compatibility.
- Until coexistence is measured in the target host, README and release notes must not write "compatible with X".

## 3. Single-session continuity, model binding and migration

- One `conversation_id` externally; never force a new window.
- Internally, checkpoints, compaction and hot/cold switching are allowed; the user perceives no generational break.
- A session binds one main model: two models may not read/write the same main context at once.
- Changing model/device requires an explicit handover:
  - freeze the old state;
  - produce a model-agnostic state card + cold-log pointer;
  - bind the new run to the new model;
  - cross-device only via offline export/import, no silent sync by default.
- Context boundary: one context = one device + one client + one session + one current main model.

## 4. Memory tiers, indexing and safety

### 4.1 L1 hot context

- Stable prefix + recent window + state card + current input + current-run tool trace.
- Window is token/byte-budget first (reference: last 10–20 turns, hard cap 50 turns configurable).
- Single tool output hard-truncated (example 2k–4k tokens); large outputs keep only the truncation + pointer + hash.

### 4.2 L2 summary/state card

- Background asynchronous, generated by a cheap model, thinking off by default.
- Must keep: turn/time range, confirmed facts, open questions/blockers, key variables/paths/commands/return codes/IDs/error strings, cold-log pointers, archive-range declaration.
- Per-item budget example 3k–8k, hard cap 10k; over-budget deletion priority:
  open blockers > key paths and IDs > recent changes > narrative.
- Per-entry evidence anchoring: fact_id + evidence_pointer + evidence_hash + version/time + confidence.
- The model only polishes and must not change key numbers/paths/IDs; a fact that cannot be anchored in the raw log is refused entry to the index.
- Summary self-check gate: at generation, output the path/command/ID list, refuse to write if anything is missing; sample 1 in 10 for a dual-model diff, anomalies go to the log.

### 4.3 L3 cold log and GC

- Append-only raw archive, not injected by default, looked up by raw_pointer.
- Auditable tiered archive: hot shards complete, cold shards may be compressed/merged but keep manifest/hash/fact anchors.
- GC by reference count/TTL/shard rotation; an invalid pointer returns POINTER_EXPIRED and falls back to the fact anchor.
- Index: sharded storage, load only the latest N entries, atomic write (temp file + rename), never admit unverified dirty data to the index.

### 4.4 Paths and TOCTOU

- raw_pointer/artifact_pointer whitelist limited to under memory/, realpath/resolve checks against ../ and symlink traversal.
- Anti-TOCTOU: verify hash / snapshot read after opening the file handle.
- External web/tool content is marked untrusted; V1 does structured extraction with schema whitelists as far as possible, raw text never enters the main control; never claim "a tag is isolation".

---

## 5. Retrieval anti-snowball and anti-confident-hallucination

- Retrieval results are ephemeral by default, not written back to B, dropped next turn.
- Persistence condition: the model output explicitly cites a summary entity (path/ID/number/error string/[ref: sum_x]), and the retrieval/cold log has a unique hit this turn with a passing source hash check — only then is the pointer persisted into the state card.
- Not cited or check failed: refuse to persist, rather re-query next turn.
- The state card must carry an archived-range declaration (which turns/files are archived, call time_context first, never fabricate from memory).
- Anti-hallucination test: when asked about an archived fact, check whether the tool is called first rather than making it up.

## 6. Cold-start offline distillation (handover)

- Flow:
  1. deterministic script extracts hard facts (regex/JSON/return code/path existence/timestamp/tool_call_id/file change/error string);
  2. a cheap model with thinking off does chunked map-reduce polishing of the narrative;
  3. produce the state card + index;
  4. failure/timeout/unanchorable → degrade to "hard-fact list + raw_pointer", never fabricate.
- Per-run hard caps: max read bytes/chunks/output tokens/timeout.
- Incremental distillation: process only logs added after the last checkpoint; old logs are archived untouched.
- run-ephemeral tool results entering L2: only state changes/key return codes/paths/IDs/cold pointers; raw large outputs are not fed to the polishing model.
- Priority: cold-log offline distillation > tail-append trigger while old cache is hot; at worst accept one rebuild, never repeat.

## 7. Sub-agent protocol and circuit breaking

- Returns only: status + result_summary(≤2000 tokens) + raw_log_pointer.
- On failure attach: error_code + last_error_summary(≤300 tokens) + evidence_pointer.
- max_tokens_per_task tiers: light=4000 / standard=20000 / heavy=global budget approval hard ceiling, separate from result_summary≤2000.
- artifact second fetch: expand_artifact(pointer, section, limit), max_expand_calls=2, per-call limit 2000, counted in the total budget.
- Circuit breaking: max_steps, timeout, total token cap; on failure return only status and pointer.
- Cancel propagation: main controller timeout/interrupt cascades a cancel token, stopping later steps and retries; admit that an already-issued single LLM request cannot be recalled, never claim "cancel = billing stops".
- Never feed raw flooding logs back into the main context.
## 8. Dual-field probe, budget and ledger

- Probe position: at the adapter/egress point where the final payload is assembled.
- rawPromptTokens before trimming (including tool schema/hidden-prefix estimate); sentPromptTokens after trimming.
- Recorded per request, aggregated per turn; retries/stream interruptions listed separately.
- Reconciliation primary source: real API usage; local tokenizer deviation is only an anomaly hint, no hard 5% false alarm.
- Explicit mapping of cached fields (OpenAI cached_tokens, Anthropic cache read/creation, etc.); without the field report only the trimmed amount, do not pass it off as a hit rate.
- Pre-send budget reservation: input + max output + tool estimate + sub-agent budget, debit the ledger before sending.
- Probe logs are redacted, no keys/PII, retention period set.

---

## 9. Acceptance, golden set and baseline

- Golden set of 30–50 long-session tasks, annotated with key entities/paths/decisions/open items; a regression gate, not a statistical-significance claim.
- Fixed conditions: model version, temperature, tool mock/network latency, cache hot/cold, A/B cross order.
- Deterministic hard gates:
  - sentPromptTokens over cap pass rate 100%;
  - archived-entity recall rate ≥95% (state the denominator and version coverage explicitly);
  - cost/duplicate tool calls do not degrade beyond the guard line;
  - summary self-check pass rate and sampled diff anomaly rate.
- Must-watch task metrics: task success rate, answer accuracy, human takeover rate, false-degradation rate, duplicate tool call count, P50/P95 latency, cost per hundred turns.
- Baselines: full-history single session / fixed sliding window / simple rolling summary / stateless pure RAG / this approach.
- Public benchmarks are reference only; private long sessions rely on self-built reproducible experiments.
- Cost breakdown includes main chain, sub-agents, background summary, cold distillation, retries; compaction rebuild booked separately.

## 10. Fail-Closed, recovery and single-write queue

- Pre-send Guard:
  sentPromptTokens <= hardCap, prefix manifest matches, state card/archive declaration version legal, tool output truncated, crop_active=true, budget reservation passed.
  Any failure is blocked locally.
- Abnormal degradation: stop this turn, keep the cold log, use the state card/cold distillation to open a small context or read-only degrade; never silently fall back to the full history.
  Implementation ladder (see THOUSAND_TURN_PROTOCOL Appendix A.4): `trim_card → escalate_cap (booked separately) → stop`; a prefix hash change does not degrade, it goes straight to fail-closed.
- Restart self-check: manifest/CRC/SHA256 verification; bad JSONL/half-written summaries/orphan temp isolated to quarantine/; background index rebuild + read-only fallback.
- Read-only safe-mode recovery exits: rebuild index / export state / start new run.
- Single-write queue:
  - P0 foreground (user input/tool loop/state-card critical write/Guard) must not be blocked by the background;
  - P1 background (summary/cold distillation/index rebuild) low priority, interruptible, degradable;
  - when the queue is full drop/delay P1, never block P0.
- Crash atomicity: temp file + fsync + rename per file; large files chunked + manifest version; startup recovery scan + idempotency key.
- cp.active maintained by startup self-check + per-request Guard; when not true, automatic tasks are forbidden, only manual small sessions/read-only degrade allowed.

## 11. Directory structure (planned)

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

- runtime/, real .env, raw logs and large artifacts do not enter Git and must be backed up.

---

## 12. V1 implementation order and explicit non-goals

### Phase 0 (do first, and the only thing that must be finished first)

1. independent directory + backup/export/verify scripts (minimal recovery drill: export → wipe → restore → verify passes);
2. egress trimming + raw/sent dual fields + pre-send Guard + budget reservation;
3. manual state card (with cold-log pointers) + `/compact` trigger, leave a stub for the pluggable compressor interface;
4. 5 real-task comparisons, record real API usage, output the first `raw` vs `sent` and `usage` reconciliation table;
5. release gate: only requires "fix the P0s blocking the minimal loop + produce real usage", not every known bug; pass → ship `v0.1-alpha`.

### Phase 0 verification scope

- Pre-registered per [THOUSAND_TURN_PROTOCOL.md](THOUSAND_TURN_PROTOCOL.en.md): 10-turn smoke → 50 → 200 → 1000; mock only validates the pipeline, real conclusions trust only real API `usage`.
- Egress parameters (soft/low watermarks, economics gate, state-card hard budget, `--margin` and `calib.max_ratio` calibration, real usage reconciliation, cold-log recall injection) follow protocol **Appendix A (v1.1 / A.6 / A.8)**; the minimal harness and unit tests are in [experiments/](../experiments/).
- Since v1.2: state-card entries must carry `fact_id/evidence_hash` anchors (rows without evidence are refused), single-write lock + crash recovery, `--tokenizer tiktoken`, cold-log-only probe (recorded separately from the untrimmed canary).

### Phase 1–2

- Cold-log hard-fact extraction, summary evidence anchoring, index/recovery, sub-agent length limits and circuit breaking.

### Phase 3+

- Multiple adapters, golden-set regression, multi-SA orchestration (only after the preceding validation passes).

### Explicitly not done in V1

- **compression algorithm implementation / building a compaction engine / replacing the host compressor** (that is the job of adjacent projects, see RELATED_WORK.md);
- multi-SA DAG, WAL/CAS, capability sandbox, approval chain, heavy vector database;
- auto payment/captcha/auto ordering;
- claims for numbers not measured.
