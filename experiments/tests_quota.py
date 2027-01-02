#!/usr/bin/env python3
"""quota_guard.py 的确定性测试 —— 重点：**单位不混算**。

清零花销、零网络、零 key：`python3 tests_quota.py` 全绿即通过。

背景（2026-01-02）：旧版把台账 token 直接除以 40 亿 **Credits**，
印出「已用 22,204,851 (1%)」—— 分母分子量纲不同，那个 1% 是假的
（按价目表 2/100/200 实算：3.9 亿 Credits = **9.8%**）。
现在：credits 额度按价目表实算；没价目表的才要求 --credits-per-token，否则拒绝。
"""
import contextlib
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quota_guard as Q  # noqa: E402


def _write_run(root, name, model, prompt, completion=0, cached=0):
    """造一份 events.jsonl：一行无 usage，一行 api_usage。"""
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "events.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"turn": 0, "note": "no usage"}) + "\n")
        f.write(json.dumps({
            "turn": 1, "model": model,
            "api_usage": {"prompt_tokens": prompt, "completion_tokens": completion,
                          "cached_tokens": cached},
        }) + "\n")


def _call(runs, argv):
    old_runs, old_argv = Q.RUNS, sys.argv
    Q.RUNS, sys.argv = runs, ["quota_guard.py"] + argv
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = Q.main()
    finally:
        Q.RUNS, sys.argv = old_runs, old_argv
    return rc, buf.getvalue()


def test_credits_formula():
    """Credits = 未命中×100 + 命中×2 + 输出×200；cached > prompt 时按 prompt 截断。"""
    assert Q.credits_of(100, 20, 5, (2, 100, 200)) == 80 * 100 + 20 * 2 + 5 * 200
    assert Q.credits_of(100, 0, 0, (2, 100, 200)) == 10_000
    assert Q.credits_of(100, 999, 0, (2, 100, 200)) == 100 * 2  # 截断，不会出负的未命中


def test_tokens_unit_pass():
    """token 额度：够 → 放行。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "glm-5.4", 200_000)
        rc, out = _call(td, ["--model", "glm-5.4", "--turns", "10"])
        assert rc == 0 and "放行" in out, (rc, out)


def test_tokens_unit_over():
    """token 额度：预计会超 → 拒绝（exit 1）。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "glm-5.4", 990_000)
        rc, out = _call(td, ["--model", "glm-5.4", "--turns", "10"])  # 990K + 40K > 1M
        assert rc == 1 and "拒绝" in out, (rc, out)


def test_credits_by_rate_card_pass():
    """credits 额度 + 有价目表 → 按公式实算，够用则放行（不需要 --credits-per-token）。"""
    with tempfile.TemporaryDirectory() as td:
        # 1,000,000 prompt，其中 900,000 命中 → 100K*100 + 900K*2 = 11.8M Credits
        _write_run(td, "r1", "mimo-v2.6-flash", 1_000_000, cached=900_000)
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "1"])
        assert rc == 0 and "放行" in out, (rc, out)
        assert "11,800,000" in out and "价目表" in out, out


def test_credits_by_rate_card_over():
    """实算已用超过 40 亿 Credits → 拒绝。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 50_000_000, cached=0)  # 50M*100 = 5e9
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "1"])
        assert rc == 1 and "拒绝" in out, (rc, out)
        assert "5,000,000,000" in out, out


def test_credits_without_rate_card_refused():
    """credits 额度但该模型无价目表 → 拒绝，不能拿 token 相除。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "acme-x", 1_000_000)
        rc, out = _call(td, ["--model", "acme-x", "--turns", "1",
                             "--limit", "1000000000", "--limit-unit", "credits"])
        assert rc == 1, (rc, out)
        assert "无价目表" in out and "不能相除" in out, out
        assert "--credits-per-token" in out, out


def test_credits_per_token_override():
    """--credits-per-token 可覆盖价目表 / 给无价目表的模型兜底。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 1_000_000)
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "1",
                             "--credits-per-token", "0.001"])
        assert rc == 0 and "1,000" in out, (rc, out)
        assert "未标定" in out, out


def test_used_credits_is_a_floor():
    """--used-credits（控制台读数）只增不减：取 max(实算, 读数)。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 10)
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "1",
                             "--used-credits", "3999999990"])
        assert rc == 1, (rc, out)
        rc2, out2 = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "1",
                               "--used-credits", "1000"])
        assert rc2 == 0, (rc2, out2)


def test_unknown_model_refused():
    """未知额度：默认拒绝。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "deepseek-v4.1-flash", 10_000)
        rc, out = _call(td, ["--model", "deepseek-v4.1-flash", "--turns", "1"])
        assert rc == 1 and "未知" in out, (rc, out)


def test_explicit_limit_releases_unknown():
    """未知额度 + 显式 --limit → 放行（默认单位 tokens）。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "deepseek-v4.1-flash", 10_000)
        rc, out = _call(td, ["--model", "deepseek-v4.1-flash", "--turns", "1",
                             "--limit", "1000000"])
        assert rc == 0 and "放行" in out, (rc, out)


def test_report_credits_by_rate_card_no_token_division():
    """台账：credits 行按价目表印实算值与百分比，不拿 token 相除。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 22_204_851, cached=0)
        _write_run(td, "r2", "glm-5.4", 500_000)
        rc, out = _call(td, ["--report"])
        assert rc == 0, (rc, out)
        mimo_line = [l for l in out.splitlines() if "mimo-v2.6-flash" in l][0]
        glm_line = [l for l in out.splitlines() if "glm-5.4" in l][0]
        assert "按价目表实算" in mimo_line, mimo_line
        # 22,204,851 全未命中 = 2,220,485,100 Credits → 4e9 的 56%
        assert "2,220,485,100" in mimo_line and "56%" in mimo_line, mimo_line
        assert "50%" in glm_line, glm_line


def test_report_unknown_rate_card_refuses_percent():
    """台账：credits 额度 + 无价目表 → 印「无价目表，不换算」，不印百分比。"""
    with tempfile.TemporaryDirectory() as td:
        old = dict(Q.FREE_QUOTA)
        Q.FREE_QUOTA["acme-x"] = {"limit": 1000, "unit": "credits"}
        try:
            _write_run(td, "r1", "acme-x", 1_000)
            rc, out = _call(td, ["--report"])
        finally:
            Q.FREE_QUOTA.clear()
            Q.FREE_QUOTA.update(old)
        assert rc == 0, (rc, out)
        line = [l for l in out.splitlines() if "acme-x" in l][0]
        assert "无价目表" in line and "%" not in line, line


def test_ledger_sums_across_runs():
    """台账跨 run 累加；无 api_usage 的行不计数。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "glm-5.4", 100_000)
        _write_run(td, "r2", "glm-5.4", 50_000)
        old = Q.RUNS
        Q.RUNS = td
        try:
            led = Q.ledger()
        finally:
            Q.RUNS = old
        assert led["glm-5.4"]["tokens"] == 150_000, led
        assert led["glm-5.4"]["rated"] is False, led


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
