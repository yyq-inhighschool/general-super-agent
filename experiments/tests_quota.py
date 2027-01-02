#!/usr/bin/env python3
"""quota_guard.py 的确定性测试 —— 重点：**单位不混算**。

清零花销、零网络、零 key：`python3 tests_quota.py` 全绿即通过。

背景（2026-01-02）：旧版把台账 token 直接除以 40 亿 **Credits**，
印出「已用 22,204,851 (1%)」—— 分母分子量纲不同，那个 1% 是假的。
现在：credits 额度没有显式换算率就**拒绝**，台账里也不再印假百分比。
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


def _write_run(root, name, model, tokens, rows=1):
    """造一份 events.jsonl：每行一条 api_usage。"""
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "events.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"turn": 0, "note": "no usage"}) + "\n")
        per = tokens // rows
        for i in range(rows):
            f.write(json.dumps({
                "turn": i + 1,
                "model": model,
                "api_usage": {"prompt_tokens": per, "completion_tokens": 0},
            }) + "\n")


def _call(runs, argv):
    """在指定 tasks 根下跑一次 main()，返回 (rc, stdout)。"""
    old_runs, old_argv = Q.RUNS, sys.argv
    Q.RUNS, sys.argv = runs, ["quota_guard.py"] + argv
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = Q.main()
    finally:
        Q.RUNS, sys.argv = old_runs, old_argv
    return rc, buf.getvalue()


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


def test_credits_without_rate_refused():
    """Credits 额度 + 台账只有 token → 必须拒绝，不能相除。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 1_000_000)
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "10"])
        assert rc == 1, (rc, out)
        assert "Credits" in out and "不能相除" in out, out
        assert "--credits-per-token" in out, out


def test_credits_with_rate_pass():
    """给了显式换算率 → 折算后够用则放行。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 1_000_000)
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "10",
                             "--credits-per-token", "0.001"])
        assert rc == 0 and "放行" in out, (rc, out)
        assert "未标定" in out, out  # 换算率来源必须写明由调用方给


def test_credits_with_rate_over():
    """折算后会超 → 拒绝。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 1_000_000)
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "200",
                             "--credits-per-token", "400", "--used-credits", "3999990000"])
        assert rc == 1 and "拒绝" in out, (rc, out)


def test_used_credits_is_a_floor():
    """--used-credits（控制台读数）只增不减：取 max(换算值, 读数)。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 10)
        rc, out = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "1",
                             "--credits-per-token", "1", "--used-credits", "3999999990"])
        assert rc == 1, (rc, out)  # 读数已接近满额 → 拒绝
        rc2, out2 = _call(td, ["--model", "mimo-v2.6-flash", "--turns", "1",
                               "--credits-per-token", "1", "--used-credits", "1000"])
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


def test_explicit_limit_unit_credits_respects_units():
    """--limit 默认按 tokens；--limit-unit credits 时必须走换算分支。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "deepseek-v4.1-flash", 10_000)
        rc, out = _call(td, ["--model", "deepseek-v4.1-flash", "--turns", "1",
                             "--limit", "1000000000", "--limit-unit", "credits"])
        assert rc == 1 and "不能相除" in out, (rc, out)


def test_report_never_prints_fake_percent_for_credits():
    """台账：credits 行不印百分比，tokens 行才印。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "mimo-v2.6-flash", 22_204_851)
        _write_run(td, "r2", "glm-5.4", 500_000)
        rc, out = _call(td, ["--report"])
        assert rc == 0, (rc, out)
        mimo_line = [l for l in out.splitlines() if "mimo-v2.6-flash" in l][0]
        glm_line = [l for l in out.splitlines() if "glm-5.4" in l][0]
        assert "单位不同" in mimo_line and "%" not in mimo_line, mimo_line
        assert "50%" in glm_line, glm_line


def test_ledger_sums_across_runs_and_ignores_no_usage():
    """台账跨 run 累加；无 api_usage 的行不计数。"""
    with tempfile.TemporaryDirectory() as td:
        _write_run(td, "r1", "glm-5.4", 100_000, rows=2)
        _write_run(td, "r2", "glm-5.4", 50_000)
        old = Q.RUNS
        Q.RUNS = td
        try:
            assert Q.ledger() == {"glm-5.4": 150_000}, Q.ledger()
        finally:
            Q.RUNS = old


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
