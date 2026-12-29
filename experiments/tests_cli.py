#!/usr/bin/env python3
"""cli.py 的确定性测试：run / status / verify / export / import / 续跑。

全用 mock provider，不花 token。`python3 tests_cli.py` 全绿即通过。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "cli.py")
TASKS = os.path.join(HERE, "data", "tasks.jsonl")


def cli(*args, check=True):
    p = subprocess.run([sys.executable, CLI, *args], cwd=HERE,
                       capture_output=True, text=True)
    if check and p.returncode != 0:
        raise AssertionError("cli %s 失败 rc=%s\n%s\n%s" % (args, p.returncode, p.stdout, p.stderr))
    return p


def make_run(d, turns=6, cap=800):
    cli("run", "--tasks", TASKS, "--turns", str(turns), "--cap", str(cap),
        "--out", d, "--provider", "mock", "--budget-tokens", "300000",
        "--degrade", "stop")
    return d


def test_verify_passes_on_fresh_mock_run():
    with tempfile.TemporaryDirectory() as td:
        run = make_run(os.path.join(td, "run1"), 6)
        p = cli("verify", "--run", run)
        assert "11/11 通过" in p.stdout, p.stdout


def test_status_reads_progress():
    with tempfile.TemporaryDirectory() as td:
        run = make_run(os.path.join(td, "run1"), 5)
        p = cli("status", "--run", run)
        assert "进度      : 5 轮" in p.stdout, p.stdout


def test_export_import_roundtrip_and_resume():
    with tempfile.TemporaryDirectory() as td:
        r1 = make_run(os.path.join(td, "run1"), 6)
        pack = os.path.join(td, "state.zip")
        p = cli("export", "--run", r1, "-o", pack, "--note", "unit-test")
        assert "6 轮" in p.stdout, p.stdout
        assert os.path.getsize(pack) > 0
        with zipfile.ZipFile(pack) as z:
            assert "manifest.json" in z.namelist()
            m = json.loads(z.read("manifest.json"))
            assert m["magic"] == "gsa-state/1"
            assert m["turn_done"] == 6 and "state.json" in m["files"]

        r2 = os.path.join(td, "run2")
        cli("import", "--from", pack, "--to", r2)
        st = json.load(open(os.path.join(r2, "state.json"), encoding="utf-8"))
        assert st["turn_done"] == 6

        # 从第 7 轮续跑，事件不能断档
        cli("run", "--tasks", TASKS, "--turns", "9", "--cap", "800",
            "--out", r2, "--provider", "mock", "--budget-tokens", "300000",
            "--degrade", "stop")
        evs = [json.loads(l) for l in open(os.path.join(r2, "events.jsonl"), encoding="utf-8")]
        assert [e["turn"] for e in evs] == list(range(1, 10)), [e["turn"] for e in evs]
        # 重启后第一轮：前缀不变、A+B 只是延长（不是重建），不会把整段历史重新全价发一遍
        first = evs[6]
        assert first["turn"] == 7 and first["ab_continuity"] == "extend", first
        assert first["prefix_hash"] == evs[5]["prefix_hash"], (first["prefix_hash"], evs[5]["prefix_hash"])
        assert "prefix_changed" not in [e.get("reason") for e in evs]
        cli("verify", "--run", r2)


def test_import_refuses_overwrite_without_force():
    with tempfile.TemporaryDirectory() as td:
        r1 = make_run(os.path.join(td, "run1"), 3)
        pack = os.path.join(td, "state.zip")
        cli("export", "--run", r1, "-o", pack)
        p = cli("import", "--from", pack, "--to", r1, check=False)
        assert p.returncode == 2 and "已有 state.json" in p.stdout, p.stdout
        cli("import", "--from", pack, "--to", r1, "--force")


def test_import_rejects_tampered_pack():
    with tempfile.TemporaryDirectory() as td:
        r1 = make_run(os.path.join(td, "run1"), 3)
        pack = os.path.join(td, "state.zip")
        cli("export", "--run", r1, "-o", pack)
        bad = os.path.join(td, "bad.zip")
        with zipfile.ZipFile(pack) as src, zipfile.ZipFile(bad, "w") as dst:
            for n in src.namelist():
                data = src.read(n)
                if n == "state.json":
                    data = data.replace(b'"turn_done": 3', b'"turn_done": 99')
                dst.writestr(n, data)
        p = cli("import", "--from", bad, "--to", os.path.join(td, "runX"), check=False)
        assert p.returncode == 2 and "sha256 对不上" in p.stdout, p.stdout


def test_verify_catches_violation():
    with tempfile.TemporaryDirectory() as td:
        run = make_run(os.path.join(td, "run1"), 4)
        evp = os.path.join(run, "events.jsonl")
        evs = [json.loads(l) for l in open(evp, encoding="utf-8")]
        evs[2]["sent_tokens"] = evs[2]["limit"] + 50          # 人为造一条本地超限
        evs[3]["ab_continuity"] = "rebuild"                    # rebuild 但没压缩
        with open(evp, "w", encoding="utf-8") as f:
            for e in evs:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        p = cli("verify", "--run", run, check=False)
        assert p.returncode == 1
        assert "FAIL sent_tokens ≤ limit" in p.stdout
        assert "FAIL rebuild 只出现在压缩轮" in p.stdout


def test_canary_in_card_not_reinjected():
    with tempfile.TemporaryDirectory() as td:
        run = make_run(os.path.join(td, "run1"), 12)
        evs = [json.loads(l) for l in open(os.path.join(run, "events.jsonl"), encoding="utf-8")]
        e10 = next(e for e in evs if e["turn"] == 10)
        assert e10["recall"]["skipped_in_card"] == ["CANARY-A"], e10["recall"]
        assert e10["recall"]["injected"] == [], e10["recall"]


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
