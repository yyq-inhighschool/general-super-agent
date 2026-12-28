#!/usr/bin/env python3
"""v1.4 图片集（多张图合一块、块长有界）的确定性测试。

全用 mock provider，不花 token。`python3 tests_image_set.py` 全绿即通过。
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
SET_TASKS = os.path.join(HERE, "data", "image_set_tasks.jsonl")
IMAGE_TASKS = os.path.join(HERE, "data", "image_tasks.jsonl")
CANARY = os.path.join(HERE, "data", "canary.json")


def run_harness(out, tasks, turns, *extra):
    p = subprocess.run([sys.executable, HARNESS, "--tasks", tasks, "--turns", str(turns),
                        "--cap", "800", "--out", out, "--provider", "mock", *extra],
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


def make_set_task_file(td, specs, probe_image=None, probe_detail="细节"):
    """在临时目录造一个多图任务集。specs: [(name, bytes, caption)] 或只给张数。

    返回临时 tasks.jsonl 路径。
    """
    os.makedirs(td, exist_ok=True)
    shutil.copy(CANARY, os.path.join(td, "canary.json"))
    img_dir = os.path.join(td, "images")
    os.makedirs(img_dir, exist_ok=True)
    atts = []
    for i, sp in enumerate(specs, 1):
        name, data, cap = sp
        with open(os.path.join(img_dir, name), "wb") as f:
            f.write(data)
        atts.append({"id": "img-%d" % i, "path": "images/" + name, "caption": cap, "mime": "image/png"})
    tasks = [{"turn": 1, "kind": "image", "text": "这一批截图一起登记。", "attachments": atts},
             {"turn": 2, "kind": "image_probe", "image_id": probe_image or "img-1",
              "text": "看这张原图。", "image_detail": probe_detail}]
    tp = os.path.join(td, "tasks.jsonl")
    with open(tp, "w", encoding="utf-8") as f:
        for t in tasks[:2 if probe_image else 1]:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return tp


def specs_n(n, cap_len=24, prefix="shot"):
    out = []
    for i in range(1, n + 1):
        cap = ("截图%03d：编号 ID-%03d，窗口 11-%02d，" % (i, i, i % 20 + 1)) + ("备注" * max(0, cap_len // 2))
        out.append(("%s%02d.png" % (prefix, i), b"\x89PNG\r\n\x1a\n" + ("p%d" % i).encode() * 8, cap))
    return out


def test_multi_image_turn_becomes_one_set_block():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"), SET_TASKS, 5)
        st, evs = load(out)
        sets = st.get("image_sets") or {}
        assert list(sets) == ["set-1"], list(sets)
        s = sets["set-1"]
        assert s["members"] == ["img-1", "img-2", "img-3"], s
        assert s["shown"] == 3 and s["pointer_only"] == 0 and s["omitted"] == 0, s
        assert s["tokens"] <= 200, s
        e1 = evs[0]
        assert e1["images"]["sets"][0]["id"] == "set-1"
        assert [x["set_id"] for x in e1["images"]["ingested"]] == ["set-1"] * 3
        t1 = [h["text"] for h in st["history"] if h["turn"] == 1 and h["role"] == "user"][0]
        assert "[图片集·文字版·原图未随请求发送] [set-1] 共 3 张" in t1
        assert "[图片摘要" not in t1
        assert all(("att://" in t1 and ("[img-%d]" % i) in t1) for i in (1, 2, 3))
        assert all(v["set_id"] == "set-1" for v in st["images"].values())
        assert len(os.listdir(os.path.join(out, "images", "blobs"))) == 3
        assert all(e["images"]["bytes_sent"] == 0 for e in evs)


def test_set_block_bounded_with_many_images():
    with tempfile.TemporaryDirectory() as td:
        tp = make_set_task_file(os.path.join(td, "t"), specs_n(20, cap_len=60))
        out = run_harness(os.path.join(td, "r"), tp, 1,
                          "--image-set-max-tokens", "150", "--image-set-max-items", "8")
        st, evs = load(out)
        s = st["image_sets"]["set-1"]
        assert s["tokens"] <= 150, s
        assert s["shown"] + s["pointer_only"] <= 8, s
        assert s["omitted"] == 20 - s["shown"] - s["pointer_only"] >= 12, s
        assert len(st["images"]) == 20
        assert len(os.listdir(os.path.join(out, "images", "blobs"))) == 20
        t1 = [h["text"] for h in st["history"] if h["turn"] == 1 and h["role"] == "user"][0]
        assert "…余" in t1 and "张" in t1
        import harness as H
        block = t1.split("\n", 1)[1]
        assert H.est(block) <= 150, (H.est(block), block[:80])
        assert evs[0]["sent_tokens"] <= evs[0]["limit"]
        assert evs[0]["images"]["bytes_sent"] == 0


def test_many_images_do_not_escalate_or_block():
    with tempfile.TemporaryDirectory() as td:
        tp = make_set_task_file(os.path.join(td, "t"), specs_n(30, cap_len=40))
        p = subprocess.run([sys.executable, HARNESS, "--tasks", tp, "--turns", "1", "--cap", "800",
                            "--out", os.path.join(td, "r"), "--provider", "mock", "--degrade", "stop"],
                           cwd=HERE, capture_output=True, text=True)
        assert p.returncode == 0, p.stdout + p.stderr
        st, evs = load(os.path.join(td, "r"))
        e = evs[0]
        assert st["turn_done"] == 1
        assert st["totals"]["blocked"] == 0 and st["totals"].get("escalations", 0) == 0
        assert e["cap_escalated"] is False and e["guard_ok"] is True
        assert e["images"]["sets"][0]["omitted"] > 0
        assert e["images"]["sets"][0]["tokens"] <= 200
        assert e["sent_tokens"] <= e["limit"]
        assert e["images"]["bytes_sent"] == 0


def test_omitted_image_still_viewable():
    with tempfile.TemporaryDirectory() as td:
        tp = make_set_task_file(os.path.join(td, "t"), specs_n(12), probe_image="img-12", probe_detail="状态：done")
        out = run_harness(os.path.join(td, "r"), tp, 2, "--image-set-max-items", "2")
        st, evs = load(out)
        s = st["image_sets"]["set-1"]
        assert s["shown"] + s["pointer_only"] <= 2 and s["omitted"] == 10, s
        v = evs[1]["images"]["viewed"][0]
        assert v["ok"] is True and v["id"] == "img-12", v
        assert evs[1]["image_probe"]["detail_hit"] is True
        assert "状态：done" in evs[1]["answer_excerpt"]


def test_set_cap_zero_leaves_no_text_block():
    with tempfile.TemporaryDirectory() as td:
        tp = make_set_task_file(os.path.join(td, "t"), specs_n(3))
        out = run_harness(os.path.join(td, "r"), tp, 1, "--image-set-max-tokens", "0")
        st, evs = load(out)
        s = st["image_sets"]["set-1"]
        assert s["tokens"] == 0 and s["omitted"] == 3, s
        t1 = [h["text"] for h in st["history"] if h["turn"] == 1 and h["role"] == "user"][0]
        assert t1 == "这一批截图一起登记。", t1
        assert len(st["images"]) == 3
        p = cli("verify", "--run", out)
        assert "10/10 通过" in p.stdout, p.stdout


def test_dedupe_within_set():
    with tempfile.TemporaryDirectory() as td:
        sp = specs_n(2)
        sp2 = sp + [("same.png", sp[0][1], "重复上传，不应再算一张")]
        tp = make_set_task_file(os.path.join(td, "t"), sp2)
        out = run_harness(os.path.join(td, "r"), tp, 1)
        st, evs = load(out)
        assert len(st["images"]) == 2
        s = st["image_sets"]["set-1"]
        assert s["members"] == ["img-1", "img-2"], s
        ing = evs[0]["images"]["ingested"]
        assert [x["dedup"] for x in ing] == [False, False, True]
        assert len(os.listdir(os.path.join(out, "images", "blobs"))) == 2


def test_single_image_keeps_old_format():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"), IMAGE_TASKS, 1)
        st, _ = load(out)
        assert (st.get("image_sets") or {}) == {}
        t1 = [h["text"] for h in st["history"] if h["turn"] == 1 and h["role"] == "user"][0]
        assert "[图片摘要·文字版·原图未随请求发送] [img-1]" in t1


def test_verify_and_export_import_on_set_run():
    with tempfile.TemporaryDirectory() as td:
        out = run_harness(os.path.join(td, "r"), SET_TASKS, 5)
        p = cli("verify", "--run", out)
        assert "10/10 通过" in p.stdout, p.stdout
        pack = os.path.join(td, "s.zip")
        cli("export", "--run", out, "-o", pack)
        dst = os.path.join(td, "restored")
        cli("import", "--from", pack, "--to", dst)
        assert len(os.listdir(os.path.join(dst, "images", "blobs"))) == 3
        p = cli("verify", "--run", dst)
        assert "10/10 通过" in p.stdout, p.stdout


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
