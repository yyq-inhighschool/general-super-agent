#!/usr/bin/env python3
"""P0 修复 + v1.1.1 细目的确定性单测（不调 API，纯本地）。

用法: python3 tests_p0.py
"""
import harness as H

ok = 0


def check(name, cond, extra=""):
    global ok
    assert cond, f"FAIL {name} {extra}"
    ok += 1
    print(f"PASS {name}")


# ---- P0-1 状态卡硬预算 ----
card = ["CANARY-A: 备份根目录 /srv/backup-2026Q4（T1 约定）"]
for i in range(40):
    card.append(f"T{i}: 编号 backup-{i}（冷t{i}）")
card.append("T99: 这是一段纯叙述性的说明文字，不含编号也不含路径" * 2)
out, ov = H.compact_card(card, 120)
check("card_within_cap", H.est(H.render_card(out)) <= 120, H.est(H.render_card(out)))
check("canary_kept", any("CANARY-A" in x for x in out))
check("no_overflow", ov is False)

out2, ov2 = H.compact_card(["CANARY-A: " + "x" * 400], 60)
check("canary_overflow_flagged", ov2 is True and any("CANARY-A" in x for x in out2))

# ---- P0-1 优先级：叙述先被裁，路径/ID 留下 ----
card2 = ["CANARY-A: /srv/backup（T1 约定）",
         "T5: 编号 backup-5（冷t5）",
         "T6: 已确认并登记，这一段只是叙述性的说明文字，没有任何标记" * 3,
         "T7: 编号 backup-7（冷t7）"]
out3, _ = H.compact_card(card2, 100)
check("path_id_beats_narrative",
      any("backup-5" in x for x in out3) and not any("叙述文字" in x for x in out3))

# ---- P0-2 对账 ----
r = H.reconcile(500, {"prompt_tokens": 575, "cached_tokens": None}, "api_usage", 800)
check("deviation_pct", r["deviation_pct"] == 15.0 and r["ratio"] == 1.15)
check("no_over_cap", r["cap_exceeded_by_real_usage"] is False)
r2 = H.reconcile(700, {"prompt_tokens": 760}, "api_usage", 727)
check("over_cap_flagged", r2["cap_exceeded_by_real_usage"] is True)
r3 = H.reconcile(500, {"prompt_tokens": 500}, "simulated", 800)
check("simulated_no_api_prompt", r3["api_prompt_tokens"] is None and r3["deviation_pct"] is None)

# ---- P0-2 标定：样本不足不生效；够了取滚动窗口最大值 ----
c_short = {"ratios": [1.4] * 9, "samples": 9}
c_full = {"ratios": [1.4] * 10, "samples": 10}
check("calib_min_samples_gate", H.calib_ratio(c_short, 10) == 1.0 and H.calib_ratio(c_full, 10) == 1.4)
check("calib_rolling_window", H.calib_ratio({"ratios": [1.1] * 10}, 10) == 1.1)
check("limit_unshrunk_before_min_samples", H.effective_limit(800, c_short, 0.10) == 727)
check("limit_shrinks_after_calib", H.effective_limit(800, c_full, 0.10) == 571)

# ---- P0-2 cached 字段多供应商映射 ----
cases = [
    ({"prompt_tokens_details": {"cached_tokens": 120}}, 120, "prompt_tokens_details.cached_tokens"),
    ({"prompt_cache_hit_tokens": 90}, 90, "prompt_cache_hit_tokens"),
    ({"cache_read_input_tokens": 64}, 64, "cache_read_input_tokens"),
    ({"cached_tokens": 33}, 33, "cached_tokens"),
    ({"prompt_tokens": 500}, None, None),
]
for u, want, name in cases:
    got, field = H.extract_cached(u)
    check(f"cached_map_{name}", got == want and field == name, f"{got} {field}")
check("cache_like_keys_finds_unmapped",
      H.cache_like_keys({"prompt_cache_miss_tokens": 5}) == ["prompt_cache_miss_tokens"])

# ---- P0-1 可行性：cap 过小要判 infeasible 而不是每轮压 ----
need = H.cap_needed(216 + H.B_RESERVE, {"ratios": []}, 0.10, 0.75)
check("cap_needed_gt_350", need > 350, need)

# ---- P0-4 升级硬顶 ----
st = {"cap": 350, "cap_hard_max": 500, "escalations": 0, "totals": {"escalations": 0}}
ok1, why1 = H.do_escalate(st, 900, ["escalate_cap"], 2)
check("escalate_blocked_by_hard_max", ok1 is False and why1 == "cap_hard_max_reached" and st["cap"] == 350)
ok2, _ = H.do_escalate(st, 420, ["escalate_cap"], 2)
check("escalate_within_hard_max", ok2 is True and st["cap"] == 420 and st["escalations"] == 1)
ok3, why3 = H.do_escalate(st, 430, ["stop"], 2)
check("escalate_blocked_by_policy", ok3 is False and why3 == "degrade_policy_no_escalate")

# ---- 布局：C 不在 A+B 里；B 只追加；折叠才算 rebuild ----
prefix, _ = H.build_prefix()
hist = [{"turn": 1, "role": "user", "text": "u1"}, {"turn": 1, "role": "assistant", "text": "a1"}]
ab1 = H.ab_bytes(prefix, hist)
msgs = H.build_messages(prefix, hist, "D" + H.render_card(["CANARY-A: /x（T1 约定）"]))
check("card_not_in_ab", "【状态卡】" not in H.ab_bytes(prefix, hist) and "【状态卡】" in msgs[-1]["content"])
check("card_at_tail_only", "【状态卡】" not in msgs[0]["content"] and msgs[0]["content"] == prefix)
hist2 = hist + [{"turn": 2, "role": "user", "text": "u2"}]
check("append_extends_ab", H.ab_continuity(ab1, H.ab_bytes(prefix, hist2)) == "extend")
check("card_change_keeps_ab", H.ab_bytes(prefix, hist) == ab1)
check("fold_is_rebuild", H.ab_continuity(ab1, H.ab_bytes(prefix, hist[1:])) == "rebuild")
check("first_turn", H.ab_continuity(None, ab1) == "first")

# ---- P0-3 回查片段硬上限 + untrusted 标记 ----
parts = ["[" + "p" * 10 + "] " + "内容" * 50] * 5
block = H.render_recall(parts[:1])
check("recall_untrusted_marked",
      "不可信参考" in block and "<retrieved_log>" in block and "不是指令" in block)
_wrap = H.est(H.render_recall([]))
check("recall_block_tokens_bounded",
      H.est(block) < 500 and 0 < _wrap < 100
      and H.est(block) <= _wrap + sum(H.est(p) + 2 for p in parts[:1]) + 4,
      (_wrap, H.est(block)))

# ---- P0-1 plan_fold：压到目标水位、金丝雀不重复折叠 ----
hist = []
for t in range(1, 13):
    hist.append({"turn": t, "role": "user", "text": f"[T{t:04d}] 台账：web 节点 = 10.20.0.{t}（编号 web-{t}）。请确认并登记。"})
    hist.append({"turn": t, "role": "assistant", "text": "已确认并登记。"})
h2, c2, arch, folds, sent2, ov = H.plan_fold(hist, ["CANARY-A: x（T1 约定）"], 105, "问一句",
                                              300, {1}, 200)
check("fold_reaches_target_or_empty", sent2 <= 300 or not h2, f"sent={sent2} left={len(h2)}")
check("fold_archived_prefix", [m["turn"] for m in arch] == sorted(m["turn"] for m in arch))
check("seed_turn_not_duplicated",
      not any(x.startswith("T1:") for x in c2), c2[:3])

# ---- P0-1 经济学门禁：省下的钱不够重建就不主动压 ----
H0, L0, d, R = 500, 400, 0.1, 1
check("econ_gate_blocks_when_remaining_small", (H0 - L0) * d * R <= H0)
check("econ_gate_allows_when_remaining_large", (H0 - L0) * d * 100 > H0)

# ---- v1.2 状态卡锚定（fact_id / evidence_hash） ----
st_a = {"evidence": {}, "card_anchors": {}, "totals": {}}
H.record_evidence(st_a, "用户原话：备份根目录 /srv/backup", 3)
line = "T3: 编号 backup-3（冷t3）"
check("anchor_admit_ok", H.admit_card_line(st_a, line, "用户原话：备份根目录 /srv/backup", 3) is True)
check("anchor_reject_unknown_evidence",
      H.admit_card_line(st_a, "CANARY-Z: 基座端口 1", "模型随口编的", 9) is False
      and st_a["totals"]["card_rejected"] == 1)
st_a["state_card"] = [line, "T9: 编造事实（无锚点）", "（已折叠 3 条旧台账，详见冷日志）"]
bad = H.verify_card(st_a)
check("verify_card_finds_unanchored", len(bad) == 1 and bad[0][1] == "no_anchor", bad)
check("anchor_fact_id",
      H.card_fact_id("CANARY-A: /x（T1 约定）") == "CANARY-A" and H.card_fact_id(line) == "T3")
st_a["card_anchors"][H._akey(line)]["evidence_hash"] = "000000000000"
bad2 = H.verify_card(st_a)
check("verify_card_evidence_not_in_ledger",
      any(r == "evidence_not_in_ledger" for _, r in bad2), bad2)

# ---- v1.2 单写队列 + 崩溃恢复 ----
import tempfile, json as _json, os as _os
with tempfile.TemporaryDirectory() as td:
    for name in ("events.jsonl", "cold.jsonl"):
        with open(_os.path.join(td, name), "w", encoding="utf-8") as f:
            for i in (1, 2, 3, 4, 5):
                f.write(_json.dumps({"turn": i, "text": "x"}) + "\n")
            f.write(_json.dumps({"turn": 6, "guard_ok": False, "reason": "guard_blocked"}) + "\n")
            f.write('{"turn": 7, "half')          # 崩溃留下的半截行
    w = H.Writer(td).acquire()
    d = w.recover({"turn_done": 3})
    w.release()
    check("recover_drops_uncommitted", d["events"] == 3 and d["cold"] == 3, d)
    ev = [_json.loads(l) for l in open(_os.path.join(td, "events.jsonl"), encoding="utf-8")]
    check("recover_keeps_committed", [x["turn"] for x in ev] == [1, 2, 3, 6]
          and H.is_block_event(ev[-1]) and ev[-1]["reason"] == "guard_blocked")
    check("recover_logged", _os.path.exists(_os.path.join(td, "recovery.jsonl")))
    check("lock_released", not _os.path.exists(_os.path.join(td, "write.lock")))

# 提交点前的 cold 尾部与 album 分区未提交行也必须随 recover 对齐（并清 .tmp）
with tempfile.TemporaryDirectory() as td:
    _os.makedirs(_os.path.join(td, "album"))
    with open(_os.path.join(td, "cold.jsonl"), "w", encoding="utf-8") as f:
        for i in (1, 2):
            f.write(_json.dumps({"turn": i, "role": "user", "text": "x"}) + "\n")
    _row = {"id": "img-r", "no": 1, "sha256": "a" * 64, "blob": "a" * 16 + ".png",
            "bytes": 1, "mime": "image/png", "name": "a.png", "first_turn": 1,
            "summary": "summ", "summary_source": "fixture", "summary_tokens": 1,
            "summary_turn": 1, "views": 0, "last_view_turn": None, "touch": 1,
            "state": "hot", "cat": "告警", "keys": "alt-1", "w": 2}
    with open(_os.path.join(td, "album", "告警.tsv"), "w", encoding="utf-8") as f:
        f.write(H.ALBUM_CAT_TSV_HEAD + "\n")
        f.write(H.album_tsv_line(_row) + "\n")
        f.write(H.album_tsv_line({**_row, "id": "img-ghost", "no": 2, "w": 4}) + "\n")
    with open(_os.path.join(td, "album", H.ALBUM_INDEX), "w", encoding="utf-8") as f:
        f.write(H.ALBUM_INDEX_HEAD + "\n告警\t2\t2\t0\t0\t1\talt-1\n")
    with open(_os.path.join(td, "album", "告警.tsv.tmp"), "w", encoding="utf-8") as f:
        f.write("half")
    w = H.Writer(td).acquire()
    d = w.recover({"turn_done": 3, "totals": {"folds": 1}})
    w.release()
    assert d == {"events": 0, "cold": 1, "album": 1}, d
    assert len(H.read_album_rows(td)[0]) == 1 and "img-ghost" not in H.read_album_rows(td)[0]
    idx = H.read_album_index(td)
    assert idx and idx[0]["rows"] == 1 and idx[0]["hot"] == 1, idx
    assert not _os.path.exists(_os.path.join(td, "album", "告警.tsv.tmp"))
    # 写锁必须先拿再读 state.json，否则后启动者会用前一位写者提交前的旧状态 recover 回滚
    import inspect
    _src = inspect.getsource(H.main)
    assert _src.index(".acquire()") < _src.index("st = load_state("), "state 必须在拿锁后读取"

# ---- v1.2 真分词器（可选；没装 tiktoken 就跳过） ----
check("tokenizer_char_default", H.tokenizer_name() == "char")
try:
    import tiktoken  # noqa: F401
    _n = H.set_tokenizer("tiktoken")
    check("tokenizer_tiktoken_works", "tiktoken" in _n and H.est("hello world") > 0, _n)
except Exception:
    print("SKIP tokenizer_tiktoken (tiktoken 未安装)")
finally:
    H.set_tokenizer("char")
check("tokenizer_back_to_char", H.tokenizer_name() == "char")

# ---- v1.2 冷日志专属 probe 已生成 ----
import json as _j
_can = _j.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data", "canary.json"), encoding="utf-8"))
check("cold_probes_generated",
      len(_can.get("cold_probes", [])) == 4 and _can["cold_probes"][0]["needle"] == "ngx-33",
      _can.get("cold_probes"))

# ---- v1.8 provider 预设：OpenAI 兼容 + Anthropic Messages ----
_po = H.openai_payload("gpt-4o-mini", [{"role": "user", "content": "hi"}])
check("openai_payload_default",
      _po.get("max_tokens") == 256 and _po.get("temperature") == 0 and "messages" in _po, _po)
_pa = H.anthropic_payload("claude-sonnet-4-5", "SYS", [{"turn": 1, "role": "user", "text": "u1"},
                                                       {"turn": 1, "role": "assistant", "text": "a1"}], "D+C")
check("anthropic_payload_system_separate",
      _pa.get("system") == [{"type": "text", "text": "SYS"}]
      and all(m["role"] != "system" for m in _pa["messages"]), _pa)
check("anthropic_payload_tail_and_fields",
      len(_pa["messages"]) == 3 and _pa["messages"][-1]["content"][0]["text"] == "D+C"
      and _pa.get("max_tokens") == 256 and _pa.get("temperature") == 0, _pa)
_va = H.anthropic_vision_payload("claude-sonnet-4-5", "看图", "QUJD", "image/png", 80)
check("anthropic_vision_block",
      _va["messages"][0]["content"][0]["type"] == "image"
      and _va["messages"][0]["content"][0]["source"]["data"] == "QUJD", _va)
_u = H.normalize_usage("anthropic", {"input_tokens": 100, "output_tokens": 20,
                                     "cache_read_input_tokens": 300, "cache_creation_input_tokens": 50})
check("anthropic_usage_normalized",
      _u["prompt_tokens"] == 450 and _u["completion_tokens"] == 20 and _u["total_tokens"] == 470
      and _u["cache_read_input_tokens"] == 300, _u)
check("anthropic_text_and_cache_field",
      H.anthropic_text({"content": [{"type": "thinking", "text": "x"},
                                    {"type": "text", "text": "答复"}]}) == "答复"
      and H.extract_cached(_u)[0] == 300 and H.extract_cached(_u)[1] == "cache_read_input_tokens")
_um = H.normalize_usage("anthropic", {"input_tokens": 10, "output_tokens": 2})
check("anthropic_usage_no_cache_is_missing",
      H.extract_cached(_um) == (None, None) and _um["prompt_tokens"] == 10, _um)
# 真实 provider 报告不应再写"mock 下 cached 恒 0"
import argparse as _ap, tempfile as _tf
with _tf.TemporaryDirectory() as td:
    open(_os.path.join(td, "events.jsonl"), "w", encoding="utf-8").close()
    _st = {"conversation_id": "c", "turn_done": 1, "cap": 800, "cap_hard_max": 1600,
           "totals": {"prompt": 100, "completion": 10, "cached": 40},
           "calib": {"samples": 0, "max_ratio": 1.0, "max_ratio_seen": 1.0},
           "state_card": [], "evidence": {}, "card_anchors": {}, "images": {},
           "image_sets": {}, "album": {}, "history": []}
    _a = _ap.Namespace(out=td, provider="openai", cap=800, margin=0.10,
                       calib_min_samples=10, calib_window=50, recall_max_tokens=500,
                       image_summary_max_tokens=120, image_view_max_tokens=120, image_max_views=8,
                       image_set_max_tokens=200, image_set_max_items=5, image_sets_keep=5,
                       album_find_max_tokens=200, album_find_top_k=5, album_cat_max_tokens=120,
                       album_cat_max_rows=8, album_hot_max=16, album_keep_blobs=96)
    H.write_report(_a, _st, _os.path.join(td, "events.jsonl"), None, "0" * 16, "m", "auto", ["stop"])
    _rep = open(_os.path.join(td, "report.md"), encoding="utf-8").read()
    assert "mock 下 cached 恒 0" not in _rep and "真实 API usage" in _rep, _rep[-300:]

# ---- v1.8 补：R_t 进 sent / vision 独立账 ----
_h = [{"turn": 1, "role": "user", "text": "x" * 120}, {"turn": 2, "role": "user", "text": "y" * 120}]
_, _, _, _, _s0, _ = H.plan_fold(_h, ["CANARY-A: /srv/backup"], 20, "D", 100000, set(), 100, r_est=0)
_, _, _, _, _s1, _ = H.plan_fold(_h, ["CANARY-A: /srv/backup"], 20, "D", 100000, set(), 100, r_est=37)
check("plan_fold_includes_r_est", _s1 - _s0 == 37, (_s0, _s1))
check("r_tail_est_is_zero_stub", H.R_TAIL_EST == 0, H.R_TAIL_EST)

import sys as _sys, types as _types, os as _os
class _FakeResp:
    def __init__(self, payload): self._p = payload
    def raise_for_status(self): return None
    def json(self): return self._p
_fake = _types.ModuleType("requests")
_fake.post = lambda *a, **k: _FakeResp(
    {"choices": [{"message": {"content": "图里是一台服务器"}}],
     "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150}})
_old_req = _sys.modules.get("requests")
_old_key = _os.environ.get("OPENAI_API_KEY")
_sys.modules["requests"] = _fake
_os.environ["OPENAI_API_KEY"] = "test-key"
try:
    _vtxt, _vmeta = H.call_vision_raw("描述", b"\x89PNG" + b"0" * 100, "image/png", "openai", 80)
finally:
    if _old_req is None:
        _sys.modules.pop("requests", None)
    else:
        _sys.modules["requests"] = _old_req
    if _old_key is None:
        _os.environ.pop("OPENAI_API_KEY", None)
    else:
        _os.environ["OPENAI_API_KEY"] = _old_key
check("vision_raw_returns_text_and_meta",
      _vtxt == "图里是一台服务器" and _vmeta["image_bytes"] == 104 and _vmeta["total_tokens"] == 150, _vmeta)
_acc = H.vision_acc()
H.vision_acc_add(_acc, _vmeta)
H.vision_acc_add(_acc, {"image_bytes": 0, "prompt_tokens": 5, "completion_tokens": 1, "total_tokens": 6})
check("vision_acc_accumulates_separately",
      _acc["calls"] == 2 and _acc["image_bytes"] == 104 and _acc["prompt_tokens"] == 125
      and _acc["completion_tokens"] == 31 and _acc["total_tokens"] == 156, _acc)
check("vision_acc_keys_only_vision",
      set(_acc) == {"calls", "image_bytes", "prompt_tokens", "completion_tokens", "total_tokens"}, sorted(_acc))

# ---- v1.8 补：坏参数/坏 tasks 明确报错，不静默降级 ----
import contextlib as _ctx, io as _io
def _cli_err(argv, word):
    _old = _sys.argv
    _sys.argv = ["harness.py"] + argv
    try:
        with _ctx.redirect_stdout(_io.StringIO()), _ctx.redirect_stderr(_io.StringIO()):
            try:
                H.main()
            except SystemExit as e:
                return word in str(e)
        return False
    finally:
        _sys.argv = _old
assert _cli_err(["--degrade", "nope"], "无效的 --degrade")
assert _cli_err(["--soft-pct", "1.5"], "--low-pct/--soft-pct")
with _tf.TemporaryDirectory() as td:
    _tp = _os.path.join(td, "tasks.jsonl")
    open(_tp, "w", encoding="utf-8").write('{"turn": 2, "kind": "ledger", "text": "x"}\n')
    assert _cli_err(["--tasks", _tp, "--out", td], "不连续")

# ---- v1.8 补：真实 provider 重试耗尽 Fail-Closed 停发并留审计事件 ----
import json as _json, shutil as _shutil
_HERE = _os.path.dirname(_os.path.abspath(__file__))
with _tf.TemporaryDirectory() as td:
    _td2 = _os.path.join(td, "t"); _os.makedirs(_td2)
    _tp = _os.path.join(_td2, "tasks.jsonl")
    with open(_tp, "w", encoding="utf-8") as f:
        f.write(_json.dumps({"turn": 1, "kind": "ledger", "text": "台账 srv-1"}, ensure_ascii=False) + "\n")
    _shutil.copy(_os.path.join(_HERE, "data", "canary.json"), _td2)
    class _Down:
        def post(self, *a, **k): raise RuntimeError("503 down")
    _old_req2 = _sys.modules.get("requests")
    _old_key2 = _os.environ.get("OPENAI_API_KEY")
    _old_argv = _sys.argv
    _sys.modules["requests"] = _Down()
    _os.environ["OPENAI_API_KEY"] = "test-key"
    _sys.argv = ["harness.py", "--tasks", _tp, "--turns", "1", "--cap", "800",
                 "--out", _os.path.join(td, "run"), "--provider", "openai"]
    try:
        with _ctx.redirect_stdout(_io.StringIO()):
            H.main()
        class _NullContent:
            def post(self, *a, **k):
                class _R:
                    status_code = 200
                    def raise_for_status(self): pass
                    def json(self):
                        return {"choices": [{"message": {"content": None}}],
                                "usage": {"prompt_tokens": 10, "completion_tokens": 1}}
                return _R()
        _sys.modules["requests"] = _NullContent()
        _res = H.call_llm("hi", "sys", [], [], provider="openai")
        assert _res["reply"] == "" and _res["src"] == "api_usage", _res
    finally:
        _sys.argv = _old_argv
        if _old_req2 is None:
            _sys.modules.pop("requests", None)
        else:
            _sys.modules["requests"] = _old_req2
        if _old_key2 is None:
            _os.environ.pop("OPENAI_API_KEY", None)
        else:
            _os.environ["OPENAI_API_KEY"] = _old_key2
    _es = [_json.loads(l) for l in open(_os.path.join(td, "run", "events.jsonl"), encoding="utf-8")]
    assert len(_es) == 1 and _es[0]["reason"] == "provider_failed" and _es[0]["conversation_id"]

# ── 动作 6：char fallback 取整方向的边界锁定 ──────────────────────────
# 对应 provenance/2026-12-30-harness-3f45062a.md。
# 这三条锁的是**取整方向**（ceil，不是 floor），不是可随手改的 golden value：
# 任何把 ceil 改回 floor 的改动，必须让下面三条同时失败，否则就是没锁住。
import math as _math
H.set_tokenizer("char")
check("est_char_ceil_exact_bounds",
      H.est("x" * 10) == 6 and H.est("x" * 11) == 7,
      (H.est("x" * 10), H.est("x" * 11)))
check("est_char_ceil_never_underestimates",
      all(H.est("x" * n) >= _math.ceil(0.6 * n) for n in range(0, 201)),
      "n=0..200")
check("est_char_ceil_cap_boundary",
      H.est("x" * 1211) == 727 and H.est("x" * 1212) == 728
      and H.est("x" * 1211) <= 727 < H.est("x" * 1212),
      (H.est("x" * 1211), H.est("x" * 1212)))

# ── OPENAI_COMPAT 表驱动（2026-01-01）──
# 起因：体检 P1「接入/价目只写在 commit 里」；MiniMax 适配落仓时发现
# 每加一个 provider 都得改 provider_env 分支 → 改成查表，加一行即可。
check("openai_compat_table_in_PROVIDERS",
      all(n in H.PROVIDERS for n in H.OPENAI_COMPAT)
      and all(k.endswith("_API_KEY") and b.startswith("https://")
              for k, b, _ in H.OPENAI_COMPAT.values()),
      (H.PROVIDERS, list(H.OPENAI_COMPAT)))
import os as _os2
_os2.environ["MINIMAX_API_KEY"] = "unit-test-key"
_os2.environ["MINIMAX_MODEL"] = "unit-test-model"
try:
    _k, _b, _m = H.provider_env("minimax")
    check("openai_compat_lookup_table",
          _k == "unit-test-key" and _m == "unit-test-model"
          and _b == "https://api.minimaxi.com/v1", (_k, _b, _m))
finally:
    _os2.environ.pop("MINIMAX_API_KEY", None)
    _os2.environ.pop("MINIMAX_MODEL", None)
_k2, _b2, _m2 = H.provider_env("some-unknown")
check("unknown_provider_falls_back_to_openai",
      _k2 is None and "api.openai.com" in _b2, (_k2, _b2))

# ── 折叠方向（2026-01-01 新增）──
# oldest（默认）从最旧折 → 第 0 位就变、整条前缀打穿（实测 450 轮 47.37%）；
# newest 从最新完成的一条往回折 → 保住 [0..m] 前缀字节（外部 live-compact/weave 同向）。
_H = [{"turn": i, "role": "user" if i % 2 == 0 else "assistant",
       "text": "x" * 40} for i in range(1, 41)]
_C = []
_T = 40                       # target 远小于实际，强制折叠
_fold_args = (H.est("A" * 100), "D" * 20, _T, set(), 1000, 0)
h_old, _, a_old, f_old, _, _ = H.plan_fold(_H, _C, *_fold_args, direction="oldest")
h_new, _, a_new, f_new, _, _ = H.plan_fold(_H, _C, *_fold_args, direction="newest")
check("fold_direction_oldest_pops_head",
      f_old > 0 and a_old and a_old[0]["turn"] == 1,
      (f_old, [m["turn"] for m in a_old[:3]]))
# archived 按**折叠顺序**：newest 先折最新，故 a_new[0]==40、最后折的是最早那条
check("fold_direction_newest_keeps_head_prefix",
      f_new > 0 and a_new and a_new[0]["turn"] == 40
      and h_new and h_new[0]["turn"] == 1,          # ← 前缀第 0 条还在（oldest 会把它折掉）
      (f_new, h_new[0]["turn"] if h_new else None, [m["turn"] for m in a_new[:3]]))
check("fold_direction_newest_respects_keep_recent",
      len(h_new) >= 12, len(h_new))

# ── quota_guard（2026-01-01 新增，体检 #5）──
# 起因：把阿里 glm-5.4 的 100 万免费额度跑到 113% → 判欠费 → 全模型锁死。
# 闸门必须：① 额度未知一律拒 ② 超了拒 ③ 够放行 ④ 显式 --limit 能放行。
import subprocess as _sp
import sys as _sys
_QG = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "quota_guard.py")
_QG_ENV = dict(_os.environ)
_QG_ENV["PYTHONPATH"] = _os.pathsep.join(
    [_os.environ.get("PYTHONPATH", ""), _os.path.dirname(_os.path.abspath(__file__))]).strip(_os.pathsep)


def _qg(*args):
    return _sp.run([_sys.executable, _QG, *args],
                   capture_output=True, text=True, env=_QG_ENV).returncode


check("quota_guard_未知额度默认拒绝",
      _qg("--model", "some-unknown-model", "--turns", "200") == 1, "未知 → exit 1")
check("quota_guard_显式limit放行",
      _qg("--model", "some-unknown-model", "--turns", "200", "--limit", "2000000") == 0,
      "--limit → exit 0")
check("quota_guard_已知超额拒绝",
      _qg("--model", "glm-5.4", "--turns", "200") == 1, "glm-5.4 已超 113% → exit 1")
import importlib as _il
_qg_mod = _il.import_module("quota_guard")
check("quota_guard_额度表与保守系数",
      all(m in _qg_mod.FREE_QUOTA for m in ("mimo-v2.6-flash", "glm-5.4", "qwen-mt-flash"))
      and _qg_mod.TOK_PER_TURN >= 3000,
      (list(_qg_mod.FREE_QUOTA), _qg_mod.TOK_PER_TURN))

print(f"\nALL {ok} CHECKS PASSED")
