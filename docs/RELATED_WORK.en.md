# RELATED_WORK — adjacent projects and coexistence boundary

> Snapshot 2026-12-28. Versions from npm / GitHub; mechanisms and numbers come from each repository's public docs, **all performance numbers are self-reported by their authors**.
> This document does two things: ① records the public-fact snapshot of adjacent implementations; ② fixes the interface boundary when coexisting in the same host.

---

## 1. Adjacent implementations (public facts)

| | billion-context | dsh-live-compact | dsh-compaction-weave |
|---|---|---|---|
| Repository | `ranxianglei/billion-context` | `Tranquillitatis-Lab/dsh-live-compact` | `NightFrost42/dsh-compaction-weave` |
| Version | 0.1.219 | 1.3.4 | 0.9.1 |
| License | MIT + attribution addendum (GitHub reports NOASSERTION) | MIT | MIT |
| Host | 20+ clients (native plugin / launcher / URL prefix) | DSH only (narrow version range) | DSH only (Node 24.9+) |
| Form | proxy, rewrites streaming request/response | plugin, rewrites session messages | replaces the official `compaction-basic` engine |
| Who decides to compact | the model calls `compress` | local rules, the model joins only at L3 | threshold + hysteresis, model writes summary + engine audits |
| Exclusive? | coexists with most, but cannot run alongside standalone extensions | yields automatically when it detects another | exclusive, mixing forbidden |
| Good for | cross-host, reversible retrieval wanted | saving money on DSH, stability | DSH long tasks, most afraid of losing constraints in summaries |

### 1.1 billion-context

- **One line**: point the agent's baseURL at the proxy; the model itself calls tools to fold old message ranges into restorable summary blocks.
- **Mechanism**: injects `compress` / `decompress` / `search_context` / `acp_status` four tools; old ranges are deactivated rather than deleted, replaced by summary blocks at render time; summary blocks can be recursively re-compacted (tier-1→2→3); triggered in steps of about 50K tokens, the most recent ~50K stays verbatim; only the suffix range is deactivated, everything before the cut point is unchanged.
- **Self-reported**: 4.5 months / 4,843 sessions / 174,327 calls / 18.76B cumulative input tokens / 204,800 window with zero overflow; heavy load 900K tokens → ~13K summary (~70×); healthy sessions 94–96% cache hit.
- **Weaknesses**: no gain if the model does not call `compress` (no proxy-side hard gate); some integrations go through cert-MITM; license has an attribution addendum; numbers self-reported.

### 1.2 dsh-live-compact

- **One line**: a DSH plugin that compacts while working, leaving everything before the cut point untouched, and never calling a model when it can be done locally.
- **Four layers**: L1 inbound archive (tool output first lands on disk as a shadow, swapped for a preview card by τ×q) → L2 deterministic small cuts (fold between complete tool steps, `text:null` reversible, latest card as the floor) → L3 phase folding (the only layer that calls a model; criterion "expected cache saving × λ > rewrite cost") → L4 window brake.
- **Failure path**: forced disk write before compaction, refuse to cut if backup or verification fails; since 1.3.2 the Windows Huorong AMSI crash is avoided via the AMSI-free `icacls.exe` + SDDL.
- **Weaknesses**: locked to a DSH version range; four layers × three tiers × dozens of env vars; yields to others; self-reported benchmark.

### 1.3 dsh-compaction-weave

- **One line**: replaces DSH's official compressor — zero-model masking first, then a checkpoint with determinism-required audit, then transactional replacement after archiving.
- **Five stages**: Stage-1 zero-model masking (head-tail preview + `history_read` pointer; persisted-output only changes unsent nodes) → hysteresis trigger (80% trigger / 20% minimum compaction / ≥90% jit end-of-step warm-up / routing lock window) → v2 four-section checkpoint (the fourth section is filled by the engine with recent user words) → A1 deterministic audit (channel isolation + boolean/scalar/polarity/source checks, supports `auditBlockOnLoss`) → zstd WAL archive + transactional replacement + BM25F three-piece lookup.
- **Weaknesses**: very heavy (314 source files, five layers, 20+ switches, tool definitions resident at ~674 tokens); benchmark maintained by the same author's harness; audit is bounded lexical rules; iterates very fast.

---

## 2. GSA's positioning

> Cross-host general session shell (single session forever, no forced window switch) + pluggable compressor + state/cold-log export and restore + dual-field egress audit + minimal Fail-Closed Guard.

Five entry points:

1. **Cross-host, model-agnostic session shell**: always one `conversation_id` externally; compressor pluggable.
2. **Exportable / migratable / restorable state and relationship anchors**: state / cold log can be exported, verified, imported; recovery drills are possible.
3. **Dual-field real-usage ledger**: `rawPromptTokens` / `sentPromptTokens` reconciled against vendor `usage`, no self-reporting, no mixed baselines.
4. **Single-session state card / cold log / model binding**: one context one device one main model; changing model is an explicit handover.
5. **Minimal egress governance**: only pre-send Guard, budget reservation, cache order, Fail-Closed (guards our own bugs, does not claim to stop bypass).

---

## 3. Coexistence / exclusion rules (written into the contract)

- weave: **exclusive**, mixing with any compaction plugin/proxy is forbidden.
- live-compact: **yields automatically** when it detects `penro-loop` / `billion-context` / `dsh-lcm` / `weave` running.
- If GSA only changes the payload at the egress layer, it may be seen by them as a "compression proxy" and trigger yielding. Therefore:

1. GSA's egress trimming **only affects the current send view** (turn/run-ephemeral), never rewrites committed history in segment `B`;
2. the compressor is **pluggable**: host default, external implementation or GSA's own; when coexisting GSA owns the session shell / budget / audit / recovery;
3. if coexistence is impossible under some host, state "pick one of two modes" explicitly (GSA shell + host default compression / the other one only), **do not claim compatibility**.
