# GSA Memory Mindmap (plugin detail page "GSA Memory" section)

> Purpose: put a read-only **GSA Memory** section on the plugin detail page, showing the layered structure of the main GSA's current memory as a mindmap;
> when a temporary GSA starts it **inherits read-only** from this snapshot, writes go to its own run directory, and by default nothing is written back to the main GSA.
> Legend: ✅ = implemented in the harness (`experiments/`); ◌ = design, not implemented yet (see `README.md` §9).
> This diagram is a **memory structure map**, not proof of effect; conclusions still trust only real50 and real `usage` after it.

## 1. Mindmap

```mermaid
mindmap
  root((Main GSA memory<br/>read-only snapshot))
    State card ✅
      Hard facts (evidence anchor att://)
      Anchor fields card_anchors
      Canary resident card
    Album ✅
      Table rows (summary + blob pointer)
      Hot / cold / archive
      Category partitions and index
      Keyword search (not semantic)
    Cold log ✅
      Per-turn raw text cold://
      Recall injection recall
    Session shell ✅
      prefix_hash / last_ab
      cap / limit / budget
    Audit ✅
      events.jsonl
      verify 11 checks
      totals accumulation
    Nodes and branches ◌
      Read-only node node_id
      Temporary GSA read-only inherit
      No write-back by default / save only on explicit keep
```

## 2. What each branch reads, and who may change it

| Branch | Where the data is | Main GSA | Temporary GSA | Status |
|---|---|---|---|---|
| State card | `state_card` / `card_anchors` in `state.json` | read/write | read-only | ✅ |
| Album | `album` in `state.json` + `album/` partitions | read/write | read-only | ✅ |
| Cold log | `cold.jsonl` (`cold://` pointer) | write | read-only | ✅ |
| Session shell | `state.json` top level: `turn_done` / `prefix_hash` / `last_ab` | read/write | independent copy | ✅ |
| Audit | `events.jsonl`, `cli verify` | append-only | read-only | ✅ |
| Nodes / branches | designed `node_id` (`README.md` §9.3) | append-only | fork from a node | ◌ |

## 3. The "GSA Memory" section on the plugin detail page (placement spec)

- **Position**: a separate card above the body of the plugin detail page, titled `GSA Memory`, top-right badge `read-only snapshot`.
- **Card content (top to bottom)**:
  1. Snapshot header: `turn_done` / first 8 chars of `prefix_hash` / generation time; show "live snapshot" when there is no node, `node_id` when there is.
  2. The mindmap from §1 (static render, branches collapsible).
  3. One line of explanation: a temporary GSA inherits read-only from this snapshot and does not write back to the main memory.
- **Refresh**: updated when the main GSA marks a node (◌) or exports a snapshot; the detail page does not poll.
- **Failure degradation**: if the snapshot cannot be read, show "memory snapshot unavailable" + diagnostic path; do not fall back to an old snapshot, do not show half data.
- **Not done**: no editing or deleting memory here, no raw conversation text, no "write back to main GSA" button.

## 4. How a temporary GSA uses this

1. Open a temporary GSA → read the read-only snapshot here (state card / album / cold-log index).
2. With a node (◌), fork from the chosen node: `card_snapshot + album_index_ref`.
3. Runtime writes go to an independent run directory; discarded wholesale at the end, or saved separately only when the user explicitly chooses "keep this part".
4. Under no circumstance is it automatically merged back into the main GSA.

## 5. Data source and example

- Snapshot header comes from `state.json` top level: `turn_done`, `prefix_hash` (first 8 chars shown), `state_card`, `card_anchors`, `album`, `totals`.
- Cold-log index comes from `cold://` pointers in `cold.jsonl`; the raw text is **not** moved into the detail page.
- Example (`experiments/runs/t1000`): `turn_done=1000`, `prefix_hash=c3b9c361…`, state card 14 lines (including 1 folded placeholder and the canary resident line).
- Visualisation page: `docs/GSA_MEMORY_MINDMAP.en.html` (a static block that can be embedded directly in the detail page).
