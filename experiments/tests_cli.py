#!/usr/bin/env python3
"""cli.py 的确定性测试：run / status / verify / export / import / 续跑。

全用 mock provider，不花 token。`python3 tests_cli.py` 全绿即通过。
"""
import hashlib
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


def _assert_block_and_injection_budget():
    """停发事件入账/verify 对齐；原图细读注入块含头尾不超过上限。"""
    import harness as H
    with tempfile.TemporaryDirectory() as td:
        rows = [json.loads(l) for l in open(TASKS, encoding="utf-8")][:2]
        rows[0]["turn"], rows[1]["turn"] = 1, 2
        rows[1]["text"] = rows[1]["text"] + " " + "长" * 3000
        tdir = os.path.join(td, "t")
        os.makedirs(tdir)
        with open(os.path.join(tdir, "tasks.jsonl"), "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        shutil.copy(os.path.join(HERE, "data", "canary.json"), tdir)
        run = os.path.join(td, "run")
        cli("run", "--tasks", os.path.join(tdir, "tasks.jsonl"), "--turns", "2",
            "--cap", "1000", "--degrade", "stop", "--out", run, "--provider", "mock")
        st = json.load(open(os.path.join(run, "state.json"), encoding="utf-8"))
        evs = [json.loads(l) for l in open(os.path.join(run, "events.jsonl"), encoding="utf-8")]
        assert st["turn_done"] == 1 and sum(1 for e in evs if H.is_block_event(e)) == 1
        assert H.is_block_event(evs[-1]) and evs[-1]["conversation_id"] and evs[-1]["provider"] == "mock"
        assert "13/13 通过" in cli("verify", "--run", run).stdout
        cli("run", "--tasks", os.path.join(tdir, "tasks.jsonl"), "--turns", "2",
            "--cap", "1000", "--cap-hard-max", "8000", "--degrade", "trim_card,escalate_cap",
            "--out", run, "--provider", "mock")
        st = json.load(open(os.path.join(run, "state.json"), encoding="utf-8"))
        evs = [json.loads(l) for l in open(os.path.join(run, "events.jsonl"), encoding="utf-8")]
        assert st["turn_done"] == 2 and sum(1 for e in evs if H.is_block_event(e)) == 1
        assert "13/13 通过" in cli("verify", "--run", run).stdout
    with tempfile.TemporaryDirectory() as td:
        run = os.path.join(td, "run")
        cli("run", "--tasks", os.path.join(HERE, "data", "image_tasks.jsonl"), "--turns", "7",
            "--cap", "1200", "--degrade", "trim_card,escalate_cap",
            "--image-view-max-tokens", "50", "--out", run, "--provider", "mock")
        for e in (json.loads(l) for l in open(os.path.join(run, "events.jsonl"), encoding="utf-8")):
            for v in ((e.get("images") or {}).get("viewed") or []):
                if v.get("ok"):
                    assert v["tokens"] <= 50 and e["sent_tokens"] <= e["limit"], (v, e["turn"])


def test_verify_passes_on_fresh_mock_run():
    with tempfile.TemporaryDirectory() as td:
        run = make_run(os.path.join(td, "run1"), 6)
        p = cli("verify", "--run", run)
        assert "13/13 通过" in p.stdout, p.stdout
        # cold.jsonl 多出未提交行必须被 verify 抓住
        with open(os.path.join(run, "cold.jsonl"), "a", encoding="utf-8") as f:
            f.write('{"turn": 6, "ghost": true}\n')
        p = cli("verify", "--run", run, check=False)
        # 加 ghost 行后：13 条里挂 1 条 → 12/13（原为 10/11，随检查项 11→13 同步）
        assert "12/13 通过" in p.stdout and "cold=" in p.stdout, p.stdout
    _assert_block_and_injection_budget()


def test_status_reads_progress():
    import harness as H
    with tempfile.TemporaryDirectory() as td:
        run = make_run(os.path.join(td, "run1"), 5)
        p = cli("status", "--run", run)
        assert "进度      : 5 轮" in p.stdout, p.stdout
        # 写锁：原来用"两进程真并发抢锁、断言一个赢一个输"，
        # 但 mock 跑得太快，赢家常在输家检查前就释放锁 → 输家按死锁回收后也返回 0，
        # 断言 [0,1] 得到 [0,0] 而偶发失败（本套件曾报 6/7、7/8）。
        # 改成两个**确定性**场景，覆盖同一套锁语义且不依赖时序：
        #   a) 锁被**活着的**别的 pid 持有 → 两个进程都必须被明确拒绝（rc=1）
        #   b) 锁是**死 pid** 的残留 → 可回收，进程正常跑通并 verify 11/11
        def _spawn(out):
            return [subprocess.Popen(
                [sys.executable, CLI, "run", "--tasks", TASKS, "--turns", "5",
                 "--cap", "800", "--out", out, "--provider", "mock"],
                cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for _ in range(2)]

        # a) 活锁：写入一个必然存活的 pid（本测试进程自己的 pid 对子进程而言是"别人"）
        race_live = os.path.join(td, "race_live")
        os.makedirs(race_live)
        with open(os.path.join(race_live, "write.lock"), "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        rcs_live = [q.wait() for q in _spawn(race_live)]
        assert rcs_live == [1, 1], ("活锁必须两个都拒绝", rcs_live)
        err = open(os.path.join(race_live, "write.lock"), encoding="utf-8").read()
        assert err.strip() == str(os.getpid()), "活锁不得被别人改写"

        # b) 死锁残留：pid 必然不存在 → 回收后正常跑通
        race_dead = os.path.join(td, "race_dead")
        os.makedirs(race_dead)
        with open(os.path.join(race_dead, "write.lock"), "w", encoding="utf-8") as f:
            f.write("999999")
        rcs_dead = [q.wait() for q in _spawn(race_dead)]
        # 死锁必须可回收：至少一个进程跑通（两个先后成功也算合法 —— 它们被锁串行化了）
        assert 0 in rcs_dead, ("死锁残留必须能被回收", rcs_dead)
        assert "13/13 通过" in cli("verify", "--run", race_dead).stdout
        # 空锁文件（pid 未写完的历史竞态窗口）可按死锁回收，且不留 .pid 临时锁
        empty = os.path.join(td, "empty_lock")
        os.makedirs(empty)
        open(os.path.join(empty, "write.lock"), "w", encoding="utf-8").close()
        w = H.Writer(empty).acquire()
        assert open(w.lock_path, encoding="utf-8").read() == str(os.getpid())
        assert not os.path.exists(w.lock_path + "." + str(os.getpid()))
        w.release()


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
            assert not any(n.endswith(".tmp") for n in z.namelist())

        # 崩溃残留的 .tmp 文件不进状态包
        os.makedirs(os.path.join(r1, "album"), exist_ok=True)
        open(os.path.join(r1, "album", "告警.tsv.tmp"), "w", encoding="utf-8").write("half")
        cli("export", "--run", r1, "-o", pack)
        with zipfile.ZipFile(pack) as z:
            assert not any(n.endswith(".tmp") for n in z.namelist()), z.namelist()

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
        assert first["run_epoch"] == 2, first.get("run_epoch")
        assert json.load(open(os.path.join(r2, "state.json"), encoding="utf-8"))["run_epoch"] == 2
        assert "prefix_changed" not in [e.get("reason") for e in evs]
        cli("verify", "--run", r2)


def test_import_refuses_overwrite_without_force():
    with tempfile.TemporaryDirectory() as td:
        r1 = make_run(os.path.join(td, "run1"), 3)
        pack = os.path.join(td, "state.zip")
        cli("export", "--run", r1, "-o", pack)
        p = cli("import", "--from", pack, "--to", r1, check=False)
        assert p.returncode == 2 and "已有 state.json" in p.stdout, p.stdout

        # --force 覆盖要清掉受管理的旧文件，否则旧分区/原图残留导致 verify 失败
        os.makedirs(os.path.join(r1, "album"), exist_ok=True)
        open(os.path.join(r1, "album", "告警.tsv"), "w", encoding="utf-8").write("x\t1\n")
        os.makedirs(os.path.join(r1, "images", "blobs"), exist_ok=True)
        open(os.path.join(r1, "images", "blobs", "ghost.png"), "wb").write(b"x")
        p = cli("import", "--from", pack, "--to", r1, "--force")
        assert "已恢复" in p.stdout, p.stdout
        assert not os.path.exists(os.path.join(r1, "album", "告警.tsv"))
        assert not os.path.exists(os.path.join(r1, "images", "blobs", "ghost.png"))
        assert "13/13 通过" in cli("verify", "--run", r1).stdout

        # 状态包拒绝 manifest 路径穿越
        evil = os.path.join(td, "evil.zip")
        with zipfile.ZipFile(evil, "w") as z:
            z.writestr("manifest.json", json.dumps({"magic": "gsa-state/1", "files": {
                "../escaped.txt": {"sha256": hashlib.sha256(b"x").hexdigest()}}}))
            z.writestr("../escaped.txt", b"x")
        p = cli("import", "--from", evil, "--to", os.path.join(td, "evil_dst"), check=False)
        assert p.returncode == 2 and "路径穿越" in p.stdout, p.stdout
        assert not os.path.exists(os.path.join(td, "escaped.txt"))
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

        # 伪造停发事件（会话不一致 / turn 越界）应被第 1 项抓到
        fake = dict(evs[-1])
        fake.update({"guard_ok": False, "reason": "guard_blocked",
                     "conversation_id": "conv-other", "provider": "mock"})
        with open(evp, "a", encoding="utf-8") as f:
            f.write(json.dumps(fake, ensure_ascii=False) + "\n")
        p = cli("verify", "--run", run, check=False)
        assert p.returncode == 1 and "FAIL events/cold 与 state 计数一致" in p.stdout, p.stdout

        # 未记账的孤儿原图应被第 11 条抓到（磁盘原图缓存必须有上界、盘账一致）
        bdir = os.path.join(run, "images", "blobs")
        os.makedirs(bdir, exist_ok=True)
        orphan = os.path.join(bdir, "orphan.bin")
        open(orphan, "wb").write(b"x")
        p = cli("verify", "--run", run, check=False)
        assert p.returncode == 1 and "未记账原图" in p.stdout, p.stdout
        os.remove(orphan)

        # 重启续跑首轮若不是 extend（伪造 rebuild 且无压缩），必须被 AB 连续性项抓到
        cli("run", "--tasks", TASKS, "--turns", "6", "--cap", "800",
            "--out", run, "--provider", "mock", "--budget-tokens", "300000",
            "--degrade", "stop")
        evs = [json.loads(l) for l in open(evp, encoding="utf-8")]
        e5 = next(e for e in evs if e["turn"] == 5)
        assert e5["run_epoch"] == 2 and e5["ab_continuity"] == "extend", (e5["run_epoch"], e5["ab_continuity"])
        e5["ab_continuity"] = "rebuild"
        with open(evp, "w", encoding="utf-8") as f:
            for e in evs:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        p = cli("verify", "--run", run, check=False)
        assert p.returncode == 1 and "FAIL AB 连续性" in p.stdout, p.stdout


def test_canary_in_card_not_reinjected():
    with tempfile.TemporaryDirectory() as td:
        run = make_run(os.path.join(td, "run1"), 12)
        evs = [json.loads(l) for l in open(os.path.join(run, "events.jsonl"), encoding="utf-8")]
        e10 = next(e for e in evs if e["turn"] == 10)
        assert e10["recall"]["skipped_in_card"] == ["CANARY-A"], e10["recall"]
        assert e10["recall"]["injected"] == [], e10["recall"]


def test_gsa_switch_off():
    """§9 显式开关：off = 状态卡不注入尾部 + 不压缩，退化为纯 append-only；
    on（默认）保持既有行为。两态都必须照样过 verify。"""
    with tempfile.TemporaryDirectory() as td:
        common = ["run", "--tasks", TASKS, "--turns", "20", "--cap", "800",
                  "--provider", "mock", "--budget-tokens", "300000", "--degrade", "stop"]

        off = os.path.join(td, "off")
        cli(*common, "--out", off, "--gsa", "off")
        st = json.load(open(os.path.join(off, "state.json"), encoding="utf-8"))
        assert st["gsa_enabled"] is False, "off 态必须落盘 gsa_enabled=false"
        assert st["totals"]["folds"] == 0, "off 态不得发生压缩: %s" % st["totals"]
        assert len(st["history"]) == 2 * st["turn_done"], \
            ("纯 append-only 应无折叠", len(st["history"]), st["turn_done"])
        p_off = cli("verify", "--run", off, check=False)
        assert p_off.returncode == 0 and "13/13" in p_off.stdout, p_off.stdout

        on = os.path.join(td, "on")
        cli(*common, "--out", on)                      # 默认 --gsa on
        st2 = json.load(open(os.path.join(on, "state.json"), encoding="utf-8"))
        assert st2["gsa_enabled"] is True, "默认必须 on，否则既有快照全不可比"
        p_on = cli("verify", "--run", on, check=False)
        assert p_on.returncode == 0 and "13/13" in p_on.stdout, p_on.stdout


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
