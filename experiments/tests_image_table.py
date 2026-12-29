#!/usr/bin/env python3
"""v1.6/v1.7 图库有界 + 分区语义表的确定性测试（全 mock，不花 token）。

覆盖：album/<cat>.tsv + _index.tsv 是唯一账本、state 热区有界、原图 GC 有界、同图重传补回、
      image_find / image_probe（原图 vs 表转述）、续跑/迁移、journal 压实、verify 抓篡改。
`python3 tests_image_table.py` 全绿即通过。
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gen_album_tasks as G  # noqa: E402
import harness as H  # noqa: E402
import tests_image_album as A  # noqa: E402

make_album = A.make_album
run_harness = A.run_harness
load = A.load
cli = A.cli


def tsv_lines(out):
    """v1.7：表按分类分区，这里把所有数据行（不分文件）读出来。"""
    d = os.path.join(out, "album")
    out_lines = []
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".tsv") or fn == H.ALBUM_INDEX:
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            out_lines += [l for l in f.read().splitlines() if l.strip() and not l.startswith("#")]
    return out_lines


def test_default_bounds_state_and_blob_cache():
    """120 张图（默认 hot 64 / keep 96）：表 120 行连续，热区 64 条，原图 96 张，purged 24；state 不随张数涨。"""
    with tempfile.TemporaryDirectory() as td:
        tp, _, n = make_album(td, 120, [{"kind": "text", "text": "先到这里。"}])
        out = run_harness(os.path.join(td, "r"), tp, n)
        st, evs = load(out)
        rows, _ = H.read_album_rows(out)
        assert os.path.isdir(os.path.join(out, "album"))
        assert os.path.exists(os.path.join(out, "album", "_index.tsv"))
        assert not os.path.exists(os.path.join(out, "album.tsv"))     # v1.7 新 run 不再写单表
        assert len(rows) == 120 and sorted(r["no"] for r in rows.values()) == list(range(1, 121))
        assert all(r.get("cat") for r in rows.values())
        assert len(st["images"]) == 64 and all(v["state"] == "hot" for v in st["images"].values())
        assert os.listdir(os.path.join(out, "images", "blobs")).__len__() == 96
        al = st["album"]
        assert (al["rows"], al["hot"], al["cold"], al["purged"]) == (120, 64, 32, 24), al
        assert al["hot_max"] == 64 and al["keep_blobs"] == 96
        assert al["purged_total"] == 24 and al["freed_bytes"] > 0
        # state 里的热区记录大小有上界（与图库张数无关）
        assert len(json.dumps(st["images"], ensure_ascii=False)) < 40000
        assert all(e["images"]["bytes_sent"] == 0 for e in evs)
        cli("verify", "--run", out)


def test_semantic_table_rows_and_columns():
    """表行有固定列：编号/id/sha/blob/首见轮/触碰/状态/标签/摘要；状态按 hot→cold→purged 迁移。"""
    with tempfile.TemporaryDirectory() as td:
        tp, _, n = make_album(td, 20)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "8", "--album-keep-blobs", "10")
        rows, _ = H.read_album_rows(out)
        cat_files = [f for f in sorted(os.listdir(os.path.join(out, "album")))
                     if f.endswith(".tsv") and f != H.ALBUM_INDEX]
        assert cat_files
        head = open(os.path.join(out, "album", cat_files[0]), encoding="utf-8").readline()
        assert head.startswith("#") and head.count("\t") == 10
        assert len(rows) == 20
        hot = sorted(r["id"] for r in rows.values() if r["state"] == "hot")
        cold = sorted(r["id"] for r in rows.values() if r["state"] == "cold")
        purged = sorted(r["id"] for r in rows.values() if r["state"] == "purged")
        assert len(hot) == 8 and len(cold) == 2 and len(purged) == 10, (hot, cold, purged)
        r5 = rows["img-5"]
        assert r5["no"] == 5 and r5["first_turn"] == 5 and r5["state"] == "purged" and r5["touch"] == 5
        assert r5["summary"] == G.caption_for(5)            # 原图删了，语义摘要还在表里
        assert "ab-005" in r5["keys"] and len(r5["keys"].split()) <= H.ALBUM_ROW_KEYS
        r17 = rows["img-17"]
        assert r17["state"] == "hot" and r17["summary"] == G.caption_for(17)
        assert all(len(x.split("\t")) == 11 for x in tsv_lines(out))
        assert rows["img-5"]["cat"] == H.album_category(G.caption_for(5), "", rows["img-5"]["keys"])
        st, _ = load(out)
        assert len(st["images"]) == 8 and st["album"]["purged"] == 10
        cli("verify", "--run", out)


def test_hot_eviction_still_searchable_and_probe_uses_original():
    """热区只留 8 张，但表里 40 张都能被 image_find 找到；冷图原图还在 → image_probe 仍读原图。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "#1", "text": "第 1 张是什么？"},
                 {"kind": "image_probe", "image_id": "img-1", "text": "看第 1 张原图。",
                  "image_detail": "原图：状态 已归档"}]
        tp, _, n = make_album(td, 40, extra)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "8", "--album-keep-blobs", "40")
        st, evs = load(out)
        rows, _ = H.read_album_rows(out)
        assert len(st["images"]) == 8 and len(rows) == 40
        assert st["album"]["cold"] == 32 and st["album"]["purged"] == 0
        f = evs[-2]["image_find"]
        assert f["total"] == 40 and f["hits"][0]["id"] == "img-1"
        assert "#1 [img-1] att://" in evs[-2]["answer_excerpt"]
        ip = evs[-1]["image_probe"]
        assert ip["viewed"] is True and ip["source"] == "original" and ip["detail_hit"] is True, ip
        assert evs[-1]["images"]["viewed"][0]["source"] == "original"
        assert "已归档" in evs[-1]["answer_excerpt"]
        cli("verify", "--run", out)


def test_blob_gc_purges_original_but_keeps_table_row():
    """keep_blobs=6：原图只留 6 张，purged 行的检索不再给 att:// 指针，标 (t轮·仅表)，表行照留。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_find", "query": "#1", "text": "第 1 张是什么？"},
                 {"kind": "image_find", "query": "#25", "text": "第 25 张是什么？"}]
        tp, _, n = make_album(td, 30, extra)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "8", "--album-keep-blobs", "6")
        st, evs = load(out)
        rows, _ = H.read_album_rows(out)
        assert len(rows) == 30 and len(st["images"]) == 6
        assert len(os.listdir(os.path.join(out, "images", "blobs"))) == 6
        assert st["album"]["purged"] == 24 and st["album"]["purged_total"] == 24
        assert rows["img-1"]["state"] == "purged" and rows["img-25"]["state"] == "hot"
        assert rows["img-1"]["summary"] == G.caption_for(1)
        f1 = evs[-2]["image_find"]
        assert f1["hits"][0]["id"] == "img-1"
        assert "#1 [img-1] (t1·仅表)" in evs[-2]["answer_excerpt"]
        assert "#1 [img-1] att://" not in evs[-2]["answer_excerpt"]
        assert "#25 [img-25] att://" in evs[-1]["answer_excerpt"]
        gc = [e["images"]["gc"] for e in evs if e.get("images", {}).get("gc")]
        assert gc and sum(len(g["purged"]) for g in gc) == 24
        assert sum(g["freed_bytes"] for g in gc) > 0
        assert all(e["images"]["bytes_sent"] == 0 for e in evs)
        cli("verify", "--run", out)


def test_probe_purged_image_is_converted_from_table_only():
    """原图已 GC：image_probe 不报错，按语义表那一行转述（source=table），仅本轮、不进 history/cold/卡。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_probe", "image_id": "img-5", "text": "看第 5 张原图。",
                  "image_detail": "原图：状态 已归档"}]
        tp, _, n = make_album(td, 30, extra)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "8", "--album-keep-blobs", "6")
        st, evs = load(out)
        v = evs[-1]["images"]["viewed"][0]
        assert v["ok"] is True and v["source"] == "table" and 0 < v["tokens"] <= 200, v
        ip = evs[-1]["image_probe"]
        assert ip["viewed"] is True and ip["source"] == "table" and ip["detail_hit"] is None, ip
        ans = evs[-1]["answer_excerpt"]
        assert "AB-005" in ans and "语义表" in ans, ans
        assert st["totals"]["image_table_views"] == 1
        blob = os.path.join(out, "images", "blobs")
        assert len(os.listdir(blob)) == 6
        texts = [h["text"] for h in st["history"]]
        cold = os.path.join(out, "cold.jsonl")
        if os.path.exists(cold):
            texts += [json.loads(l)["text"] for l in open(cold, encoding="utf-8") if l.strip()]
        assert not any(H.ALBUM_VIEW_HEAD in x or "原图细读" in x for x in texts)
        assert not any("语义表转述" in x for x in st["card_anchors"])
        cli("verify", "--run", out)

    with tempfile.TemporaryDirectory() as td:                 # 对照：原图还在就走原图细读
        extra = [{"kind": "image_probe", "image_id": "img-29", "text": "看第 29 张原图。",
                  "image_detail": "原图：状态 已归档"}]
        tp, _, n = make_album(td, 30, extra)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "8", "--album-keep-blobs", "6")
        _, evs = load(out)
        assert evs[-1]["image_probe"]["source"] == "original"
        assert evs[-1]["image_probe"]["detail_hit"] is True
        assert "已归档" in evs[-1]["answer_excerpt"]


def test_reupload_purged_image_restores_blob_same_no():
    """原图被 GC 的旧图再传一次：认回原编号、不重调摘要、补回原图、touch 刷新，GC 改清别人。"""
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image", "text": "把第一张再传一次。",
                  "attachments": [{"id": "again", "path": "images/album/p001.png",
                                   "caption": "重复上传，不该重新摘要", "mime": "image/png"}]},
                 {"kind": "image_probe", "image_id": "img-1", "text": "看第 1 张原图。",
                  "image_detail": "原图：编号 AB-001"}]
        tp, _, n = make_album(td, 20, extra)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "4", "--album-keep-blobs", "4")
        st, evs = load(out)
        ing = evs[-2]["images"]["ingested"][0]
        assert ing["dedup"] is True and ing["id"] == "img-1" and ing["no"] == 1, ing
        rows, _ = H.read_album_rows(out)
        assert len(rows) == 20 and rows["img-1"]["summary"] == G.caption_for(1)   # 仍是原摘要，不是"重复上传"
        assert rows["img-1"]["state"] == "hot" and rows["img-1"]["touch"] == 21
        blobs = os.listdir(os.path.join(out, "images", "blobs"))
        assert len(blobs) == 4 and rows["img-1"]["blob"] in blobs, blobs
        assert "img-1" in st["images"] and st["album"]["purged"] == 16
        assert evs[-1]["image_probe"]["source"] == "original"
        assert evs[-1]["image_probe"]["detail_hit"] is True
        cli("verify", "--run", out)


def test_resume_twice_keeps_table_and_limits():
    """分两次跑（25 + 40 轮）：第二次从 album.tsv 重放，编号/热区/原图上限都接得上。"""
    with tempfile.TemporaryDirectory() as td:
        tp, _, n = make_album(td, 40)
        out = os.path.join(td, "r")
        run_harness(out, tp, 25, "--album-hot-max", "6", "--album-keep-blobs", "8")
        run_harness(out, tp, n, "--album-hot-max", "6", "--album-keep-blobs", "8")
        st, evs = load(out)
        rows, _ = H.read_album_rows(out)
        assert st["turn_done"] == 40 and len(rows) == 40
        assert sorted(r["no"] for r in rows.values()) == list(range(1, 41))
        assert len(st["images"]) == 6 and len(os.listdir(os.path.join(out, "images", "blobs"))) == 8
        assert st["album"]["purged"] == 32
        assert len(evs) == 40 and len({r["id"] for r in rows.values()}) == 40
        cli("verify", "--run", out)


def test_migration_from_v15_state_only_run():
    """v1.5 旧 run（没有 album/ 分区、state.images 里没有 state/touch/keys）：续跑时自动迁成表。"""
    with tempfile.TemporaryDirectory() as td:
        tp, _, n = make_album(td, 10)
        out = os.path.join(td, "r")
        run_harness(out, tp, 6)
        sp = os.path.join(out, "state.json")
        st = json.load(open(sp, encoding="utf-8"))
        import shutil
        shutil.rmtree(os.path.join(out, "album"))
        st.pop("album", None)
        for rec in st["images"].values():                 # 抹成 v1.5 的字段集
            for k in ("state", "touch", "keys", "set_id"):
                rec.pop(k, None)
        json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        run_harness(out, tp, n)
        st, _ = load(out)
        rows, _ = H.read_album_rows(out)
        assert os.path.exists(os.path.join(out, "album", "_index.tsv"))
        assert len(rows) == 10 and sorted(r["no"] for r in rows.values()) == list(range(1, 11))
        assert all(r["summary"] for r in rows.values())
        assert len(st["images"]) == 10 and st["album"]["rows"] == 10
        cli("verify", "--run", out)


def test_verify_flags_table_and_bound_tampering():
    """verify 抓：表缺一行（编号不连续）/ 热区上限被改小 / 热区原图被删。"""
    with tempfile.TemporaryDirectory() as td:
        tp, _, n = make_album(td, 24)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "6", "--album-keep-blobs", "6")
        cli("verify", "--run", out)
        rows, _ = H.read_album_rows(out)
        tsv = H.album_cat_file(out, rows["img-3"]["cat"])
        orig = open(tsv, encoding="utf-8").read()
        lines = orig.splitlines(True)
        kept = [l for l in lines if "\timg-3\t" not in l]      # 把 img-3 的所有行都删掉 → 编号断档
        assert len(kept) < len(lines)
        open(tsv, "w", encoding="utf-8").write("".join(kept))
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and "编号不连续" in p.stdout, p.stdout
        open(tsv, "w", encoding="utf-8").write(orig)

        sp = os.path.join(out, "state.json")
        st = json.load(open(sp, encoding="utf-8"))
        old_max = st["album"]["hot_max"]
        st["album"]["hot_max"] = 2
        json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and "热区超限" in p.stdout, p.stdout
        st["album"]["hot_max"] = old_max
        json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False)

        st = json.load(open(sp, encoding="utf-8"))
        blob = os.path.join(out, "images", "blobs", st["images"]["img-24"]["blob"])
        os.remove(blob)
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and "丢原图" in p.stdout, p.stdout


def test_journal_compacts_and_stays_bounded():
    """80 轮 × (新增 + 热转冷 + 清原图) 的追加日志会触发压实：行数回到「一图一行」，再继续涨也不爆。"""
    with tempfile.TemporaryDirectory() as td:
        tp, _, n = make_album(td, 80)
        out = run_harness(os.path.join(td, "r"), tp, n,
                          "--album-hot-max", "4", "--album-keep-blobs", "4")
        st, _ = load(out)
        rows, lines = H.read_album_rows(out)
        assert len(rows) == 80 and st["album"]["rows"] == 80
        assert st["album"]["compactions"] >= 1, st["album"]
        assert st["album"]["lines"] == lines, (st["album"]["lines"], lines)   # 压实后 state 行数须落盘
        assert lines <= max(H.ALBUM_COMPACT_MIN, 2 * 80) + 8, (lines, st["album"])
        assert lines <= 2 * 80 + 8
        assert len(st["images"]) == 4 and len(os.listdir(os.path.join(out, "images", "blobs"))) == 4
        assert set(os.listdir(os.path.join(out, "images", "blobs"))) <= {r["blob"] for r in rows.values()}
        cli("verify", "--run", out)


def test_state_hot_payload_flat_when_album_grows():
    """同样 hot=8：30 张和 90 张，state.images 的序列化体积一样小（不随图库张数涨）。"""
    sizes = {}
    for n in (30, 90):
        with tempfile.TemporaryDirectory() as td:
            tp, _, total = make_album(td, n)
            out = run_harness(os.path.join(td, "r"), tp, total,
                              "--album-hot-max", "8", "--album-keep-blobs", "8")
            st, _ = load(out)
            rows, _ = H.read_album_rows(out)
            assert len(rows) == n and len(st["images"]) == 8
            sizes[n] = len(json.dumps(st["images"], ensure_ascii=False))
            assert sizes[n] < 6000, sizes
    assert abs(sizes[90] - sizes[30]) < 800, sizes


def test_archive_mode_moves_blobs_and_probe_reads_archive():
    """--album-purge-mode archive：超出原图缓存的图移入 images/archive/ 不删；purged 仍不在 blobs；
    image_probe 能读归档原图（source=original）；export 带 archive；verify 仍过。"""
    import zipfile
    with tempfile.TemporaryDirectory() as td:
        extra = [{"kind": "image_probe", "image_id": "img-5", "text": "看第 5 张原图。",
                  "image_detail": "原图：状态 已归档仍可读"}]
        tp, _, n = make_album(td, 30, extra)
        out = run_harness(os.path.join(td, "r"), tp, n, "--album-hot-max", "8",
                          "--album-keep-blobs", "6", "--album-purge-mode", "archive")
        st, evs = load(out)
        rows, _ = H.read_album_rows(out)
        blobs = os.path.join(out, "images", "blobs")
        arch = os.path.join(out, "images", "archive")
        assert len(os.listdir(blobs)) == 6 and len(os.listdir(arch)) == 24, (
            len(os.listdir(blobs)), len(os.listdir(arch)))
        assert st["album"]["purge_mode"] == "archive" and st["album"]["archive_bytes"] > 0
        assert rows["img-5"]["state"] == "purged"
        assert not os.path.exists(os.path.join(blobs, rows["img-5"]["blob"]))
        assert os.path.exists(os.path.join(arch, rows["img-5"]["blob"]))
        v = evs[-1]["images"]["viewed"][0]
        assert v["ok"] is True and v["source"] == "original", v
        assert "已归档仍可读" in evs[-1]["answer_excerpt"]
        cli("verify", "--run", out)
        pack = os.path.join(td, "state.zip")
        cli("export", "--run", out, "-o", pack)
        with zipfile.ZipFile(pack) as z:
            assert any(nm.startswith("images/archive/") for nm in z.namelist())
        # 停发轮不得留下未提交的 GC/新增原图副作用（delete / archive 均验）
        import shutil
        for mode in ("delete", "archive"):
            tdir = os.path.join(td, "blk_" + mode)
            os.makedirs(tdir)
            rows = []
            for i in range(1, 5):
                att = {"id": "img-g%d" % i,
                       "path": os.path.abspath(os.path.join(HERE, "data", "images", "album", "p%03d.png" % i)),
                       "caption": "截图 %d：告警 ALT-%d。" % (i, i)}
                rows.append({"turn": i, "kind": "image",
                             "text": "第 %d 张截图。" % i + (" " + "长" * 3000 if i == 4 else ""),
                             "attachments": [att]})
            tp = os.path.join(tdir, "tasks.jsonl")
            with open(tp, "w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            shutil.copy(os.path.join(HERE, "data", "canary.json"), tdir)
            o = os.path.join(td, "blk_run_" + mode)
            run_harness(o, tp, 4, "--cap", "900", "--album-keep-blobs", "3",
                        "--album-hot-max", "3", "--album-purge-mode", mode)
            st2, evs2 = load(o)
            assert st2["turn_done"] == 3 and H.is_block_event(evs2[-1])
            assert len(os.listdir(os.path.join(o, "images", "blobs"))) == 3
            arch2 = os.path.join(o, "images", "archive")
            assert not os.path.isdir(arch2) or not os.listdir(arch2)
            cli("verify", "--run", o)
            run_harness(o, tp, 4, "--cap", "900", "--cap-hard-max", "8000",
                        "--degrade", "trim_card,escalate_cap", "--album-keep-blobs", "3",
                        "--album-hot-max", "3", "--album-purge-mode", mode)
            st3, _ = load(o)
            assert st3["turn_done"] == 4 and st3["album"]["purged"] == 1
            cli("verify", "--run", o)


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
            traceback.print_exc(limit=3)
    print("%d/%d 通过" % (ok, len(tests)))
    sys.exit(0 if ok == len(tests) else 1)


if __name__ == "__main__":
    main()
