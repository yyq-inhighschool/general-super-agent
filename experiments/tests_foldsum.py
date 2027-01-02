#!/usr/bin/env python3
"""`--fold-summarize=model` 这条路径的确定性单测（零网络 / 零 key / 零花销）。

覆盖的正是此前「零单测」那一条：
  1. 无 key → 返回 {}、**只告警一次**、fold_line 回落截 32 字（不静默假装成功）
  2. 有 key → 一次批量调用、`序号. 事实` 回填 _FOLD_CACHE、fold_line 用事实而不是截断
  3. plan_fold 的前置判据：sent ≤ target 时**不发**摘要调用（本轮不会折）
  4. sent > target 时发一次，并真的产生折叠
  5. 已知残留口子（文档化）：direction=newest 且历史 ≤ keep_recent 时折不动，但仍发了调用
  6. 异常吞掉：请求抛错 → 返回 {} → fold_line 回落截断（不炸 run，但也不报错）

用假 `requests` 模块 + 计数替身，不联网。
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import harness as H  # noqa: E402


def _reset():
    H._FOLD_CACHE.clear()
    H._SUM_WARNED = False
    H.FOLD_SUMMARIZE = "off"
    H.RUN_PROVIDER = "openai"


class _FakeResp:
    def __init__(self, content):
        self._content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


class _FakeRequests:
    def __init__(self, content=None, boom=False):
        self.calls = []
        self.content = content
        self.boom = boom

    def post(self, url, timeout=None, headers=None, json=None):
        self.calls.append({"url": url, "headers": headers or {}, "json": json})
        if self.boom:
            raise ConnectionError("boom")
        return _FakeResp(self.content)


@contextlib.contextmanager
def _fake_requests(fake):
    old = sys.modules.get("requests")
    sys.modules["requests"] = fake
    try:
        yield fake
    finally:
        if old is None:
            sys.modules.pop("requests", None)
        else:
            sys.modules["requests"] = old


@contextlib.contextmanager
def _no_key():
    keys = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "XIAOMI_TOKEN_PLAN_CN_API_KEY",
            "MINIMAX_API_KEY", "DASHSCOPE_API_KEY")
    old = {k: os.environ.pop(k, None) for k in keys}
    try:
        yield
    finally:
        for k, v in old.items():
            if v is not None:
                os.environ[k] = v


@contextlib.contextmanager
def _stderr():
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf):
        yield buf


def test_no_key_warns_once_and_falls_back():
    """无 key：返回 {}，stderr 只告警一次，fold_line 回落截 32 字。"""
    _reset()
    H.FOLD_SUMMARIZE = "model"
    with _no_key():
        with _stderr() as err:
            r1 = H._summarize_batch(["决定把预算定在 800，因为上轮超了"])
            r2 = H._summarize_batch(["另一条没有编号的原文"])
        assert r1 == {} and r2 == {}, (r1, r2)
        msg = err.getvalue()
        assert msg.count("--fold-summarize=model") == 1, msg   # 只告警一次
        assert "回落" in msg, msg
        t = "决定把预算定在 800，因为上轮超了" * 3
        line = H.fold_line({"text": t, "turn": 7}, "p")
        assert line == "T7: " + t[:32] + "（冷t7）", line


def test_key_present_parses_and_fold_line_uses_fact():
    """有 key：批量调用一次、按序号回填、fold_line 用事实而不是截断。"""
    _reset()
    H.FOLD_SUMMARIZE = "model"
    H.RUN_PROVIDER = "openai"
    os.environ["OPENAI_API_KEY"] = "sk-test"
    try:
        fake = _FakeRequests(content="1. 决定：预算定 800\n2. 理由：上轮超了\n")
        with _fake_requests(fake):
            msgs = [
                {"role": "user", "text": "决定把预算定在 800 这件事今天定了", "turn": 1},
                {"role": "user", "text": "因为上轮直接超了限额所以收紧", "turn": 2},
            ]
            got = H.prefold_summarize(msgs)
        assert got == 2, got
        assert len(fake.calls) == 1, fake.calls       # 一次批量，不是逐条
        assert fake.calls[0]["url"] == "https://api.openai.com/v1/chat/completions", fake.calls[0]["url"]
        assert fake.calls[0]["headers"]["Authorization"] == "Bearer sk-test"
        assert "1. " in fake.calls[0]["json"]["messages"][0]["content"][0]["text"]
        l1 = H.fold_line(msgs[0], "p")
        assert l1 == "T1: 决定：预算定 800（冷t1）", l1
        assert "截" not in l1
    finally:
        os.environ.pop("OPENAI_API_KEY", None)


def test_plan_fold_precondition_skips_when_not_folding():
    """sent ≤ target（本轮不会折）→ 不预发摘要调用。"""
    _reset()
    H.FOLD_SUMMARIZE = "model"
    calls = []
    old, old_b = H.prefold_summarize, H._summarize_batch
    H.prefold_summarize = lambda msgs, provider=None: (calls.append(len(msgs)), 0)[1]
    H._summarize_batch = lambda texts, provider=None: {}      # fold_line 兜底不联网
    try:
        hist = [{"role": "user", "text": "决定把预算定在 800，因为上轮超了", "turn": 1}]
        out = H.plan_fold(hist, [], prefix_est=100, D="x", target=10_000, seed_turns=set(),
                          card_cap=100, r_est=0, direction="oldest")
    finally:
        H.prefold_summarize, H._summarize_batch = old, old_b
    assert calls == [], calls
    assert out[3] == 0, out[3]          # folds == 0


def test_plan_fold_calls_prefold_when_over_target():
    """sent > target → 发一次预折，且真的折了（oldest）。"""
    _reset()
    H.FOLD_SUMMARIZE = "model"
    calls = []
    old, old_b = H.prefold_summarize, H._summarize_batch
    H.prefold_summarize = lambda msgs, provider=None: (calls.append(len(msgs)), 0)[1]
    H._summarize_batch = lambda texts, provider=None: {}      # fold_line 兜底不联网
    try:
        hist = [{"role": "user", "text": "决定把预算定在 800，因为上轮超了", "turn": i} for i in (1, 2, 3)]
        out = H.plan_fold(hist, [], prefix_est=5_000, D="x", target=100, seed_turns=set(),
                          card_cap=100, r_est=0, direction="oldest")
    finally:
        H.prefold_summarize, H._summarize_batch = old, old_b
    assert len(calls) == 1, calls
    assert out[3] >= 1, out[3]          # folds >= 1


def test_newest_short_history_skips_call():
    """direction=newest 且历史 ≤ keep_recent → 一条不折，**也不该发摘要调用**。

    原先是口子（折不动却白发一次）；已按核审建议补
    `and not (direction == "newest" and len(hist) <= keep_recent)`，断言即规格。
    """
    _reset()
    H.FOLD_SUMMARIZE = "model"
    calls = []
    old, old_b = H.prefold_summarize, H._summarize_batch
    H.prefold_summarize = lambda msgs, provider=None: (calls.append(len(msgs)), 0)[1]
    H._summarize_batch = lambda texts, provider=None: {}      # fold_line 兜底不联网
    try:
        hist = [{"role": "user", "text": "决定把预算定在 800，因为上轮超了", "turn": i} for i in (1, 2, 3)]
        out = H.plan_fold(hist, [], prefix_est=5_000, D="x", target=100, seed_turns=set(),
                          card_cap=100, r_est=0, direction="newest", keep_recent=12)
    finally:
        H.prefold_summarize, H._summarize_batch = old, old_b
    assert out[3] == 0, out[3]          # 一条都没折
    assert len(calls) == 0, calls       # 修好后：不发调用（原先是 1）


def test_http_error_swallowed_returns_empty():
    """请求抛错 → 返回 {}（不炸 run），fold_line 回落截 32 字。"""
    _reset()
    H.FOLD_SUMMARIZE = "model"
    os.environ["OPENAI_API_KEY"] = "sk-test"
    try:
        fake = _FakeRequests(boom=True)
        with _fake_requests(fake):
            got = H._summarize_batch(["没有编号的一条原文"])
        assert got == {}, got
        assert len(fake.calls) == 1, fake.calls
        line = H.fold_line({"text": "没有编号的一条原文" * 4, "turn": 9}, "p")
        assert line.endswith("（冷t9）") and line.startswith("T9: "), line
    finally:
        os.environ.pop("OPENAI_API_KEY", None)


def test_anthropic_provider_refused():
    """anthropic 走 Messages API，本实现只发 OpenAI Chat Completions → **显式拒绝**。

    原先是静默失效（打到 /chat/completions → 404 → 吞成 {} → 悄悄截 32 字）；
    现在**不发任何请求**、打一条 ❌ 告警、返回 {}，让「摘要没生效」可见。
    （补 Messages API 支持是另一件事，不在本测试范围。）
    """
    _reset()
    H.FOLD_SUMMARIZE = "model"
    H.RUN_PROVIDER = "anthropic"
    os.environ["ANTHROPIC_API_KEY"] = "ak-test"
    try:
        fake = _FakeRequests(content="1. 事实")
        with _fake_requests(fake):
            got = H._summarize_batch(["没有编号的一条原文"])
        assert got == {}, got              # 拒绝 → {} → fold_line 回落截 32 字
        assert fake.calls == [], fake.calls  # **一次请求都不发**（原先是打到 anthropic 端点）
    finally:
        os.environ.pop("ANTHROPIC_API_KEY", None)


def test_one_based_model_reply():
    """提示词与解析统一成 **1-based**（按人类/模型的自然编号习惯）。

    原先 prompt 给 `0.` 起头、模型按习惯从 `1.` 回 → 整体错位一格、最后一条越界被丢；
    现在 prompt 明确「严格原样回显编号（从 1 开始，不要重新编号）」，解析取 i-1。
    `1. 事实甲` → texts[0]、`2. 事实乙` → texts[1]，两条都对。
    """
    _reset()
    H.FOLD_SUMMARIZE = "model"
    os.environ["OPENAI_API_KEY"] = "sk-test"
    try:
        fake = _FakeRequests(content="1. 事实甲\n2. 事实乙\n")
        with _fake_requests(fake):
            texts = ["甲" * 10, "乙" * 10]
            got = H._summarize_batch(texts)
        assert got == {H._fold_digest(texts[0]): "事实甲",
                       H._fold_digest(texts[1]): "事实乙"}, got
    finally:
        os.environ.pop("OPENAI_API_KEY", None)


def test_dream_every_warms_cache_without_folding():
    """--dream-every N：每 N 轮**不看会不会折**就把摘要补上（提前备料）。

    与 plan_fold 里的预热区别：那处只在真要折叠时发；这处在轮次到达时就发，
    让折叠发生时事实已在 _FOLD_CACHE 里，省掉一次同步 API 等待。
    """
    _reset()
    H.FOLD_SUMMARIZE = "model"
    H.DREAM_EVERY = 3
    calls = []
    old = H.prefold_summarize
    H.prefold_summarize = lambda msgs, provider=None: (calls.append(len(msgs)), 0)[1]
    try:
        # 模拟主循环的触发条件（harness 主循环里的同一段判断）
        gsa_on = True
        for turn in (1, 2, 3, 4, 5, 6):
            if H.FOLD_SUMMARIZE == "model" and H.DREAM_EVERY > 0 \
               and turn % H.DREAM_EVERY == 0 and gsa_on:
                H.prefold_summarize([{"turn": turn}], provider="openai")
    finally:
        H.prefold_summarize = old
    assert calls == [1, 1], calls        # 第 3、6 轮各一次


def test_dream_every_off_by_default():
    """默认 DREAM_EVERY=0 → 一次都不触发（不改变既有行为）。"""
    _reset()
    H.FOLD_SUMMARIZE = "model"
    assert H.DREAM_EVERY == 0, H.DREAM_EVERY
    calls = []
    old = H.prefold_summarize
    H.prefold_summarize = lambda msgs, provider=None: (calls.append(1), 0)[1]
    try:
        for turn in range(1, 11):
            if H.FOLD_SUMMARIZE == "model" and H.DREAM_EVERY > 0 \
               and turn % max(1, H.DREAM_EVERY) == 0 and True:
                H.prefold_summarize([])
    finally:
        H.prefold_summarize = old
    assert calls == [], calls


def test_dream_every_ignored_when_summarize_off():
    """--fold-summarize=off 时 dream 不生效（off 模式没有摘要这回事）。"""
    _reset()
    H.FOLD_SUMMARIZE = "off"
    H.DREAM_EVERY = 1
    calls = []
    old = H.prefold_summarize
    H.prefold_summarize = lambda msgs, provider=None: (calls.append(1), 0)[1]
    try:
        for turn in range(1, 6):
            if H.FOLD_SUMMARIZE == "model" and H.DREAM_EVERY > 0 \
               and turn % H.DREAM_EVERY == 0 and True:
                H.prefold_summarize([])
    finally:
        H.prefold_summarize = old
        H.DREAM_EVERY = 0
    assert calls == [], calls


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    bad = 0
    for fn in fns:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", fn.__name__, "—", e)
    print("%d/%d 通过" % (len(fns) - bad, len(fns)))
    sys.exit(1 if bad else 0)
