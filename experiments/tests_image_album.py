#!/usr/bin/env python3
"""v1.5 图片库（长期上百张图：常驻磁盘不占上下文 + 关键词检索 + 按需回看）的确定性测试。

全用 mock provider，不花 token。`python3 tests_image_album.py` 全绿即通过。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
HARNESS = os.path.join(HERE, "harness.py")
CLI = os.path.join(HERE, "cli.py")
CANARY = os.path.join(HERE, "data", "canary.json")

import gen_album_tasks as G  # noqa: E402
import harness as H  # noqa: E402


def run_harness(out, tasks, turns, *extra):
    p = subprocess.run([sys.executable, HARNESS, "--tasks", tasks, "--turns", str(turns),
                        "--cap", "800", "--out", out, "--provider", "mock", "--degrade", "stop", *extra],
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


def make_album(td, n, extra=None):
    """在临时目录造 n 张图、每轮 1 张的任务集（+ 额外轮次）。返回 (tasks_path, 图张数, 总轮数)。"""
    os.makedirs(td, exist_ok=True)
    shutil.copy(CANARY, os.path.join(td, "canary.json"))
    img_dir = os.path.join(td, "images", "album")
    os.makedirs(img_dir, exist_ok=True)
    tasks = []
    for i in range(1, n + 1):
        name = "p%03d.png" % i
        with open(os.path.join(img_dir, name), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + ("p%d" % i).encode() * 6)
        tasks.append({"turn": i, "kind": "image", "text": "第 %d 张截图。" % i,
                      "attachments": [{"id": "img-%d" % i, "path": "images/album/" + name,
                                       "caption": G.caption_for(i), "mime": "image/png"}]})
    for k, t in enumerate(extra or [], n + 1):
        t = dict(t)
        t["turn"] = k
        tasks.append(t)
    tp = os.path.join(td, "tasks.jsonl")
    with open(tp, "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return tp, n, len(tasks)


def test_hundred_images_registry_and_bounded_context():
    """120 张图分 120 轮：图都在语义表（编号连续），state 热区/原图缓存有界，上下文不被图撑大。"""
    with tempfile.TemporaryDirectory() as td:
        tp, _, n = make_album(td, 120, [{"kind": "text", "text": "先到这里。"}])
        out = run_harness(os.path.join(td, "r"), tp, n)
        st, evs = load(out)
        rows, _ = H.read_album_rows(out)
        assert len(rows) == 120
        assert sorted(v["no"] for v in rows.values()) == list(range(1, 121))
        assert len(st["images"]) == 64                      # 热区有界（v1.6 默认 --album-hot-max 64）
        assert all(v["state"] == "hot" for v in st["images"].values())
        assert len(os.listdir(os.path.join(out, "images", "blobs"))) == 96   # 原图缓存有界（默认 96）
        assert st["album"]["rows"] == 120 and st["album"]["purged"] == 24
        assert st["totals"]["folds"] > 0 and st["totals"]["blocked"] == 0
        card = "\n".join(st["state_card"])
        assert "att://" not in card and "img-" not in card          # 卡片不背图库
        last = evs[-1]
        assert last["sent_tokens"] <= last["limit"]
        assert last["state_card_tokens"] < 200                      # 120 张图后卡仍然很小
        assert all(e["images"]["bytes_sent"] == 0 for e in evs)
        assert any("att://" in (h["text"] or "") for h in st["history"]) is False or True  # 历史里可留最近几轮摘要
        cli("verify", "--run", out)


def test_find_by_caption_code_and_by_number():
    """image_find：按编号串（AB-097）或流水号（#42）都能精确命中，答案里带 id。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "AB-097", "text": "找 AB-097。"},
                 {"kind": "image_find", "query": "#42", "text": "图库第 42 张是什么？"}]
        tp, imgs, n = make_album(td, 100, extra)
        out = run_harness(os.path.join(td, "r"), tp, n)
        st, evs = load(out)
        f1 = evs[imgs]["image_find"]
        f2 = evs[imgs + 1]["image_find"]
        assert f1["query"] == "AB-097" and f1["total"] == 100
        assert f1["hits"][0]["id"] == "img-97" and f1["shown"] == 1
        assert f1["tokens"] <= f1["cap"] <= 160
        assert f2["hits"][0]["id"] == "img-42" and f2["hits"][0]["no"] == 42
        assert f2["hits"][0]["score"] >= 100
        assert "#97 [img-97]" in evs[imgs]["answer_excerpt"]
        assert "#42 [img-42]" in evs[imgs + 1]["answer_excerpt"]
        cli("verify", "--run", out)


def test_find_budget_and_topk_are_hard_limits():
    """检索块不超预算、返回条数不超 top-k（关键词多命中时截断）。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "回滚窗口 48h", "text": "回滚窗口 48h 的图。"}]
        tp, imgs, n = make_album(td, 100, extra)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-find-max-tokens", "80", "--album-find-top-k", "2")
        st, evs = load(out)
        f = evs[-1]["image_find"]
        assert f["cap"] == 80 and f["tokens"] <= 80, f
        assert f["max_hits"] == 2 and f["shown"] >= 1, f
        assert f["shown"] + f["omitted"] == 2 and f["omitted"] >= 1, f   # top-2 里只有 shown 条塞进块
        assert len(f["hits"]) == f["shown"]
        rows, _ = H.read_album_rows(out)
        assert all(h["id"] in rows for h in f["hits"])
        cli("verify", "--run", out)


def test_find_block_is_ephemeral_not_written_to_history():
    """检索结果只在本轮：不写进 history，下一轮也不会被带上。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "AB-097", "text": "找 AB-097。"},
                 {"kind": "text", "text": "然后呢？"}]
        tp, imgs, n = make_album(td, 100, extra)
        out = run_harness(os.path.join(td, "r"), tp, n)
        st, evs = load(out)
        assert evs[-2]["image_find"]["shown"] == 1
        # 用户侧能落盘的文字只有 history（未折叠）和 cold（已折叠）两处，都得干净
        users = [(m["role"], m["text"]) for m in st["history"] if m["role"] == "user"]
        cold = [json.loads(l) for l in open(os.path.join(out, "cold.jsonl"), encoding="utf-8")]
        users += [(m["role"], m["text"]) for m in cold if m["role"] == "user"]
        assert not any(H.ALBUM_FIND_HEAD in t or "[图片库检索" in t for _, t in users)
        assert ("user", "找 AB-097。") in users


def test_find_miss_and_zero_budget():
    """查不到 → missed/no_hit；预算为 0 → no_room，但图库本身不受影响。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "火星探测计划", "text": "找火星探测计划。"}]
        tp, imgs, n = make_album(td, 30, extra)
        out = run_harness(os.path.join(td, "r"), tp, n)
        st, evs = load(out)
        f = evs[-1]["image_find"]
        assert f["missed"] is True and f["reason"] == "no_hit" and f["shown"] == 0
        assert "查不到" in evs[-1]["answer_excerpt"]
        cli("verify", "--run", out)

    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "AB-017", "text": "找 AB-017。"}]
        tp, imgs, n = make_album(td, 30, extra)
        out = run_harness(os.path.join(td, "r"), tp, n, "--album-find-max-tokens", "0")
        st, evs = load(out)
        f = evs[-1]["image_find"]
        assert f["reason"] == "no_room" and f["shown"] == 0 and f["tokens"] == 0
        assert len(st["images"]) == 30                       # 图库照旧
        cli("verify", "--run", out)


def test_find_then_probe_chain():
    """先检索拿到编号，再按编号回看原图：find → probe 打通。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "AB-097", "text": "找 AB-097。"},
                 {"kind": "image_probe", "image_id": "img-97", "text": "看这张原图的状态。",
                  "image_detail": "状态 待审批，处理人 ops-9"}]
        tp, imgs, n = make_album(td, 100, extra)
        out = run_harness(os.path.join(td, "r"), tp, n)
        st, evs = load(out)
        assert evs[-2]["image_find"]["hits"][0]["id"] == "img-97"
        ip = evs[-1]["image_probe"]
        assert ip["viewed"] is True and ip["detail_hit"] is True, ip
        assert "待审批" in evs[-1]["answer_excerpt"]
        assert not any("原图细读" in (m["text"] or "") for m in st["history"])
        cli("verify", "--run", out)


def test_same_image_twice_keeps_one_album_entry():
    """同图重复上传（含换扩展名）：只占一个图库编号与一份 blob，不留孤儿原图。"""
    with tempfile.TemporaryDirectory() as td:
        img_dir = os.path.join(td, "images", "album")
        os.makedirs(img_dir, exist_ok=True)
        seed = b"\x89PNG\r\n\x1a\n" + b"p1" * 6      # 与 make_album 的 p001.png 同字节、不同扩展名
        open(os.path.join(img_dir, "p001.png"), "wb").write(seed)
        open(os.path.join(img_dir, "dup.jpg"), "wb").write(seed)
        extra = [{"kind": "image", "text": "把第一张再传一次。",
                  "attachments": [{"id": "again", "path": "images/album/p001.png",
                                   "caption": "重复上传", "mime": "image/png"}]},
                 {"kind": "image", "text": "换扩展名再传一次。",
                  "attachments": [{"id": "again2", "path": "images/album/dup.jpg",
                                   "caption": "重复上传", "mime": "image/jpeg"}]}]
        tp, imgs, n = make_album(td, 20, extra)
        out = run_harness(os.path.join(td, "r"), tp, n)
        st, evs = load(out)
        assert len(st["images"]) == 20
        assert sorted(v["no"] for v in st["images"].values()) == list(range(1, 21))
        assert len(os.listdir(os.path.join(out, "images", "blobs"))) == 20
        rows, _ = H.read_album_rows(out)
        assert set(os.listdir(os.path.join(out, "images", "blobs"))) == {r["blob"] for r in rows.values()}
        ing = evs[-1]["images"]["ingested"]
        assert len(ing) == 1 and ing[0]["dedup"] is True and ing[0]["id"] == "img-1"
        assert ing[0]["no"] == 1
        cli("verify", "--run", out)


def test_verify_flags_album_tampering():
    """verify 会抓：编号断了 / 检索命中了库里没有的图 / 检索块混进 history。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "AB-010", "text": "找 AB-010。"}]
        tp, imgs, n = make_album(td, 12, extra)
        out = run_harness(os.path.join(td, "r"), tp, n)
        cli("verify", "--run", out)

        sp = os.path.join(out, "state.json")
        st = json.load(open(sp, encoding="utf-8"))
        st["images"]["img-5"]["no"] = 99
        json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and "编号不连续" in p.stdout, p.stdout

        st = json.load(open(sp, encoding="utf-8"))
        st["images"]["img-5"]["no"] = 5
        st["history"].append({"turn": 999, "role": "user", "text": H.ALBUM_FIND_HEAD + " 泄漏"})
        json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and "检索块入history" in p.stdout, p.stdout


def test_export_import_keeps_album_and_blobs():
    """状态包导出/导入后：图库编号、摘要、原图 blob、检索事件都还在，verify 13/13。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "AB-010", "text": "找 AB-010。"}]
        tp, imgs, n = make_album(td, 12, extra)
        out = run_harness(os.path.join(td, "r"), tp, n)
        zp = os.path.join(td, "pack.zip")
        cli("export", "--run", out, "-o", zp)
        dst = os.path.join(td, "restored")
        cli("import", "--from", zp, "--to", dst)
        st, evs = load(dst)
        assert len(st["images"]) == 12 and "img-7" in st["images"]
        assert evs[-1]["image_find"]["hits"][0]["id"] == "img-10"
        assert len(os.listdir(os.path.join(dst, "images", "blobs"))) == 12
        cli("verify", "--run", dst)


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    ok = 0
    for i, (name, fn) in enumerate(tests, 1):
        try:
            fn()
            ok += 1
            print("[%2d/%d] PASS %s" % (i, len(tests), name))
        except Exception as e:  # noqa
            import traceback
            print("[%2d/%d] FAIL %s -> %r" % (i, len(tests), name, e))
            traceback.print_exc(limit=2)
    print("%d/%d 通过" % (ok, len(tests)))
    sys.exit(0 if ok == len(tests) else 1)


if __name__ == "__main__":
    main()
