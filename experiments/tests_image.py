#!/usr/bin/env python3
"""v1.3 图片能力的确定性测试：摘要进上下文、原图按需回看、去重、限额、迁移。

全用 mock provider，不花 token。`python3 tests_image.py` 全绿即通过。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.join(HERE, "harness.py")
CLI = os.path.join(HERE, "cli.py")
TASKS = os.path.join(HERE, "data", "image_tasks.jsonl")
TEXT_TASKS = os.path.join(HERE, "data", "tasks.jsonl")


def run_harness(out, *extra):
    p = subprocess.run([sys.executable, HARNESS, "--tasks", TASKS, "--turns", "9", "--cap", "800",
                        "--out", out, "--provider", "mock", *extra],
                       cwd=HERE, capture_output=True, text=True)
    if p.returncode != 0:
        raise AssertionError("harness 失败 rc=%s\n%s\n%s" % (p.returncode, p.stdout, p.stderr))
    return out


def load(out):
    st = json.load(open(os.path.join(out, "state.json"), encoding="utf-8"))
    evs = [json.loads(l) for l in open(os.path.join(out, "events.jsonl"), encoding="utf-8")]
    return st, evs


def cli(*args, check=True):
    p = subprocess.run([sys.executable, CLI, *args], cwd=HERE, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise AssertionError("cli %s 失败 rc=%s\n%s\n%s" % (args, p.returncode, p.stdout, p.stderr))
    return p


def test_image_summaries_enter_history_raw_stays_out():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"))
        st, evs = load(out)
        imgs = st["images"]
        assert set(imgs) == {"img-1", "img-2"}, list(imgs)
        assert all(v["summary_source"] == "fixture" for v in imgs.values())
        hist = "\n".join(h["text"] for h in st["history"])
        assert "监控面板截图：3 条告警" in hist and "发布单截图：版本 v2.3.1" in hist
        assert "data:image" not in hist and "\x89PNG" not in hist
        for v in imgs.values():
            import hashlib
            p = os.path.join(out, "images", "blobs", v["blob"])
            assert os.path.exists(p), p
            assert hashlib.sha256(open(p, "rb").read()).hexdigest() == v["sha256"]
            assert v["summary"] and v["summary_tokens"] <= 80
        assert all(e["images"]["bytes_sent"] == 0 for e in evs)


def test_original_viewed_only_on_probe_and_ephemeral():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"))
        st, evs = load(out)
        by_turn = {e["turn"]: e for e in evs}
        assert by_turn[1]["images"]["viewed"] == [] and by_turn[5]["images"]["viewed"] == []
        assert by_turn[8]["images"]["viewed"] == []
        v4 = by_turn[4]["images"]["viewed"][0]
        assert v4["ok"] is True and by_turn[4]["image_probe"]["detail_hit"] is True
        assert by_turn[7]["images"]["viewed"][0]["ok"] is True
        assert st["totals"]["image_views"] == 2 and st["images"]["img-1"]["views"] == 1
        hist = "\n".join(h["text"] for h in st["history"])
        assert "原图细读" not in hist
        assert [h["text"] for h in st["history"] if h["turn"] == 4 and h["role"] == "user"] == \
            ["细看第一张原图：第三行按钮上写的是什么？"]
        assert "rollback（回滚）" in by_turn[4]["answer_excerpt"]


def test_same_sha_dedupes_summary():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"))
        st, evs = load(out)
        by_turn = {e["turn"]: e for e in evs}
        ing8 = by_turn[8]["images"]["ingested"][0]
        assert ing8["id"] == "img-1" and ing8["dedup"] is True
        assert len(st["images"]) == 2
        assert len(os.listdir(os.path.join(out, "images", "blobs"))) == 2


def test_view_limit_is_hard():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"), "--image-max-views", "1")
        st, evs = load(out)
        by_turn = {e["turn"]: e for e in evs}
        assert by_turn[4]["images"]["viewed"][0]["ok"] is True
        v7 = by_turn[7]["images"]["viewed"][0]
        assert v7["ok"] is False and v7["reason"] == "view_limit"
        assert st["totals"]["image_views"] == 1


def test_view_budget_zero_blocks_view():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"), "--image-view-max-tokens", "0")
        st, evs = load(out)
        v4 = {e["turn"]: e for e in evs}[4]["images"]["viewed"][0]
        assert v4["ok"] is False and v4["reason"] == "no_room"
        assert st["totals"]["image_views"] == 0


def test_summary_token_cap():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"), "--image-summary-max-tokens", "6")
        st, _ = load(out)
        assert all(v["summary_tokens"] <= 6 for v in st["images"].values()), \
            [(v["summary_tokens"], v["summary"]) for v in st["images"].values()]


def test_unknown_image_probe_is_refused():
    with tempfile.TemporaryDirectory() as td:
        tp = os.path.join(td, "t.jsonl")
        shutil.copy(os.path.join(HERE, "data", "canary.json"), os.path.join(td, "canary.json"))
        with open(tp, "w", encoding="utf-8") as f:
            f.write(json.dumps({"turn": 1, "kind": "image_probe", "image_id": "nope",
                                "text": "看这张原图"}, ensure_ascii=False) + "\n")
        p = subprocess.run([sys.executable, HARNESS, "--tasks", tp, "--turns", "1", "--cap", "800",
                            "--out", os.path.join(td, "r"), "--provider", "mock"],
                           cwd=HERE, capture_output=True, text=True)
        assert p.returncode == 0, p.stdout + p.stderr
        ev = json.loads(open(os.path.join(td, "r", "events.jsonl"), encoding="utf-8").readline())
        assert ev["images"]["viewed"][0] == {"id": "nope", "ok": False, "reason": "unknown_image"}


def test_verify_ten_checks_on_image_run():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"))
        p = cli("verify", "--run", out)
        assert "13/13 通过" in p.stdout, p.stdout
        assert "PASS 图片：摘要在账、原图未进 history" in p.stdout


def test_text_only_run_still_ten_checks():
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "r")
        p = subprocess.run([sys.executable, HARNESS, "--tasks", TEXT_TASKS, "--turns", "3", "--cap", "800",
                            "--out", out, "--provider", "mock"], cwd=HERE, capture_output=True, text=True)
        assert p.returncode == 0, p.stdout + p.stderr
        p = cli("verify", "--run", out)
        assert "13/13 通过" in p.stdout, p.stdout


def test_export_import_carries_blobs():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"))
        pack = os.path.join(td, "s.zip")
        cli("export", "--run", out, "-o", pack)
        dst = os.path.join(td, "restored")
        cli("import", "--from", pack, "--to", dst)
        assert len(os.listdir(os.path.join(dst, "images", "blobs"))) == 2
        p = cli("verify", "--run", dst)
        assert "13/13 通过" in p.stdout, p.stdout


def test_clip_text_never_exceeds():
    import harness as H
    s = "监控面板截图：3 条告警，编号 ALT-77，回滚窗口 48h"
    for n in (1, 3, 8, 100):
        assert H.est(H.clip_text(s, n)) <= n, (n, H.clip_text(s, n))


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
