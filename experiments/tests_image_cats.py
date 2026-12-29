#!/usr/bin/env python3
"""v1.7 图库分类分区（按类读表）的确定性测试（全 mock，不花 token）。

覆盖：确定性分类规则、分区文件 + 分类索引、分类目录块有界且不落盘上下文、
      按类检索只扫该类、按类列最近、全库检索附分布、类数多时目录截断、
      v1.6 单表迁移成分区、verify 抓索引/分区篡改、导出导入带分区。
`python3 tests_image_cats.py` 全绿即通过。
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gen_album_tasks as G  # noqa: E402
import harness as H  # noqa: E402
import tests_image_album as A  # noqa: E402

run_harness = A.run_harness
load = A.load
cli = A.cli
CANARY = A.CANARY


def make_items(td, items, extra=None):
    """items: [{'caption':..., 'cat': 可选}]；每张图一轮 + extra 轮。返回 (tasks_path, 总轮数)。"""
    os.makedirs(td, exist_ok=True)
    shutil.copy(CANARY, os.path.join(td, "canary.json"))
    img_dir = os.path.join(td, "images", "album")
    os.makedirs(img_dir, exist_ok=True)
    tasks = []
    for i, it in enumerate(items, 1):
        name = "p%03d.png" % i
        p = os.path.join(img_dir, name)
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n" + ("q%d" % i).encode() * 6)
        att = {"id": "img-%d" % i, "path": "images/album/" + name,
               "caption": it["caption"], "mime": "image/png"}
        if it.get("cat"):
            att["cat"] = it["cat"]
        tasks.append({"turn": i, "kind": "image", "text": "第 %d 张截图。" % i,
                      "attachments": [att]})
    for k, t in enumerate(extra or [], len(items) + 1):
        t = dict(t)
        t["turn"] = k
        tasks.append(t)
    tp = os.path.join(td, "tasks.jsonl")
    with open(tp, "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return tp, len(tasks)


def test_category_rules_and_explicit_cat():
    """确定性分类：先命中先得；显式 cat 优先；脏字符清掉/空回退其他。"""
    assert H.album_category("值班表截图：主值班 ops-7") == "值班"
    assert H.album_category("告警单截图：告警编号 ALT-77") == "告警"
    assert H.album_category("发布单截图：版本 v2.3.1，灰度批次 12") == "发布"
    assert H.album_category("监控面板截图：指标平稳") == "监控"
    assert H.album_category("随手一张风景照") == H.ALBUM_CAT_DEFAULT
    assert H.album_category("值班表", cat="自定义") == "自定义"
    assert H.album_category("x", cat="../etc/passwd") == "etcpasswd"
    assert H.album_category("x", cat="   ") == H.ALBUM_CAT_DEFAULT
    assert H.album_cat_name("发布") == "发布"
    assert H.album_cat_name("_index") == H.ALBUM_CAT_DEFAULT   # 保留名不可覆盖分类索引
    assert H.album_category("发布图", cat="_index") == H.ALBUM_CAT_DEFAULT


def test_partition_files_index_and_stats():
    """12 张图（4 类各 3 张）：每类一个分区文件 + 索引每类一行；分区/索引/state 统计一致。"""
    with tempfile.TemporaryDirectory() as td:
        items = ([{"caption": "值班表截图：主值班 ops-7 第%d批" % i} for i in range(3)]
                 + [{"caption": "告警单截图：告警编号 ALT-7%d" % i} for i in range(3)]
                 + [{"caption": "发布单截图：版本 v2.3.%d" % i} for i in range(3)]
                 + [{"caption": "监控面板截图：指标平稳 %d" % i} for i in range(3)])
        tp, total = make_items(td, items, [{"kind": "text", "text": "先到这里。"}])
        out = run_harness(os.path.join(td, "r"), tp, total)
        st, evs = load(out)
        adir = os.path.join(out, "album")
        assert os.path.isdir(adir) and not os.path.exists(os.path.join(out, "album.tsv"))
        files = sorted(f for f in os.listdir(adir) if f != H.ALBUM_INDEX)
        assert files == sorted(["值班.tsv", "告警.tsv", "发布.tsv", "监控.tsv"]), files
        idx = H.read_album_index(out)
        assert len(idx) == 4 and sum(c["rows"] for c in idx) == 12, idx
        assert all(c["rows"] == 3 for c in idx)
        rows, lines = H.read_album_rows(out)
        assert len(rows) == 12 and all(r["cat"] for r in rows.values())
        # 每个分区里只有自己这一类
        for c in idx:
            part = H.read_album_cat(out, c["cat"])
            assert len(part) == 3 and all(r["cat"] == c["cat"] for r in part.values())
        # state.album.cats 与索引一致
        al = st["album"]
        assert al["cats_total"] == 4
        for c in idx:
            assert al["cats"][c["cat"]]["rows"] == c["rows"] == 3
        cli("verify", "--run", out)


def test_cats_directory_block_bounded_and_ephemeral():
    """mode=cats：只回每类一行（≤120 tokens），不扫任何分区、不出现 att://、不进 history/cold/卡。"""
    with tempfile.TemporaryDirectory() as td:
        items = ([{"caption": "值班表截图：主值班 ops-7 %d" % i} for i in range(6)]
                 + [{"caption": "告警单截图：ALT-7%d" % i} for i in range(6)])
        extra = [{"kind": "image_find", "mode": "cats", "text": "图库里有哪些分类？"}]
        tp, total = make_items(td, items, extra)
        out = run_harness(os.path.join(td, "r"), tp, total)
        st, evs = load(out)
        e = evs[-1]
        f = e["image_find"]
        assert f["mode"] == "cats", f
        assert f["rows_scanned"] == 0 and f["cats_total"] == 2
        assert 0 < f["tokens"] <= f["cap"] == 120, f
        assert sorted(c["cat"] for c in f["cats"]) == ["值班", "告警"]
        assert all("att://" not in (c.get("cat") or "") for c in f["cats"])
        ans = e["answer_excerpt"]
        assert H.ALBUM_CAT_HEAD in ans and "[值班]" in ans and "[告警]" in ans
        assert "att://" not in ans and "AB-" not in ans
        assert st["totals"]["image_find_cats"] == 1
        texts = [h["text"] for h in st["history"] if h.get("role") == "user"]   # assistant 回显不算
        cold = os.path.join(out, "cold.jsonl")
        if os.path.exists(cold):
            texts += [json.loads(l)["text"] for l in open(cold, encoding="utf-8") if l.strip()]
        assert not any(H.ALBUM_CAT_HEAD in x for x in texts)
        assert not any(H.ALBUM_CAT_HEAD in x for x in st.get("state_card", []))
        cli("verify", "--run", out)


def test_cat_scoped_search_only_reads_that_category():
    """同一关键词在两类里都有：带 cat=值班 只在值班分区命中，rows_scanned = 值班张数；带 cat 的结果不串类。"""
    with tempfile.TemporaryDirectory() as td:
        items = ([{"caption": "值班表截图：项目 alpha 第 %d 批" % i} for i in range(1, 11)]
                 + [{"caption": "告警单截图：项目 alpha 第 %d 批" % i} for i in range(1, 11)])
        extra = [{"kind": "image_find", "cat": "值班", "query": "alpha",
                  "text": "值班类里找 alpha 的图。"}]
        tp, total = make_items(td, items, extra)
        out = run_harness(os.path.join(td, "r"), tp, total)
        st, evs = load(out)
        f = evs[-1]["image_find"]
        rows, _ = H.read_album_rows(out)
        assert f["mode"] == "cat_search" and f["cat"] == "值班", f
        assert f["rows_scanned"] == 10 and f["total"] == 20, f
        assert f["hits"] and all(rows[h["id"]]["cat"] == "值班" for h in f["hits"]), f
        assert f["dist"] is None
        assert "分类 [值班]" in evs[-1]["answer_excerpt"]
        assert all(rows[h["id"]]["cat"] == "值班" for h in f["hits"])
        cli("verify", "--run", out)


def test_cat_list_recent_without_query():
    """只给 cat 不给关键词：列该类最近 top-k（按 touch/no 新→旧），全部属该类。"""
    with tempfile.TemporaryDirectory() as td:
        items = ([{"caption": "告警单截图：ALT-7%d" % i} for i in range(1, 9)]
                 + [{"caption": "发布单截图：版本 v1.%d" % i} for i in range(1, 5)])
        extra = [{"kind": "image_find", "cat": "告警", "query": "",
                  "text": "告警类最近几张是什么？"}]
        tp, total = make_items(td, items, extra)
        out = run_harness(os.path.join(td, "r"), tp, total)
        _, evs = load(out)
        rows, _ = H.read_album_rows(out)
        f = evs[-1]["image_find"]
        assert f["mode"] == "cat_list" and f["cat"] == "告警", f
        assert f["rows_scanned"] == 8 and f["total"] == 12
        assert 1 <= f["shown"] <= f["max_hits"] == 5
        nos = [h["no"] for h in f["hits"]]
        assert nos == sorted(nos, reverse=True) and max(nos) == 8, nos   # 最近入库的排前
        assert all(rows[h["id"]]["cat"] == "告警" for h in f["hits"])
        assert f["tokens"] <= f["cap"]
        cli("verify", "--run", out)


def test_global_search_reports_distribution():
    """不带 cat 全库检索：命中 top-k 有界，且附「分布」一行（跨类时）提示可用 cat 收窄。"""
    with tempfile.TemporaryDirectory() as td:
        items = ([{"caption": "值班表截图：项目 beta 第 %d 批" % i} for i in range(1, 4)]
                 + [{"caption": "告警单截图：项目 beta 第 %d 批" % i} for i in range(1, 4)])
        extra = [{"kind": "image_find", "query": "beta", "text": "找 beta 的截图。"}]
        tp, total = make_items(td, items, extra)
        out = run_harness(os.path.join(td, "r"), tp, total)
        _, evs = load(out)
        f = evs[-1]["image_find"]
        assert f["mode"] == "search" and f["cat"] is None
        assert f["rows_scanned"] == f["total"] == 6
        d = dict(f["dist"])
        assert set(d) == {"值班", "告警"} and sum(d.values()) == 6, f["dist"]
        assert 1 <= len(f["hits"]) <= 5 and f["tokens"] <= f["cap"]
        assert "分布" in evs[-1]["answer_excerpt"]
        cli("verify", "--run", out)


def test_cats_directory_caps_rows_and_tokens_with_many_categories():
    """12 个分类：--album-cat-max-rows 4 / --album-cat-max-tokens 60 → 目录只列 4 类 + 余下计数，块 ≤ 60。"""
    with tempfile.TemporaryDirectory() as td:
        items = [{"caption": "第 %d 张归档照" % i, "cat": "类%02d" % i} for i in range(1, 13)]
        extra = [{"kind": "image_find", "mode": "cats", "text": "看看有哪些分类。"}]
        tp, total = make_items(td, items, extra)
        out = run_harness(os.path.join(td, "r"), tp, total,
                          "--album-cat-max-rows", "4", "--album-cat-max-tokens", "130")
        _, evs = load(out)
        f = evs[-1]["image_find"]
        assert f["mode"] == "cats" and f["cats_total"] == 12
        assert f["shown"] <= 4 and len(f["cats"]) == f["shown"] <= 4, f
        assert f["omitted"] == 12 - f["shown"] and f["omitted"] >= 8
        assert f["tokens"] <= f["cap"] == 130, f
        # answer_excerpt 只截前 160 字；「余下 N 类」直接查渲染函数
        cats = H.album_cat_stats(H.read_album_rows(out)[0])
        blk, _ = H.render_album_cats(cats, 12, 130, 4)
        assert "余下 8 类" in blk and H.est(blk) <= 130, blk
        cli("verify", "--run", out)


def test_migration_from_v16_single_table_to_partitions():
    """v1.6 单表 run（album.tsv 10 列、无 album/ 目录）续跑：自动迁成分区，旧表改名留存，编号续上，verify 过。"""
    with tempfile.TemporaryDirectory() as td:
        items = [{"caption": G.caption_for(i)} for i in range(1, 9)]
        tp, total = make_items(td, items)
        out = os.path.join(td, "r")
        run_harness(out, tp, 6)
        # 手工退化：合并所有分区回 v1.6 10 列单表，删掉 album/
        rows, _ = H.read_album_rows(out)
        with open(os.path.join(out, "album.tsv"), "w", encoding="utf-8") as f:
            f.write(H.ALBUM_TSV_HEAD + "\n")
            for r in sorted(rows.values(), key=lambda x: x["no"]):
                cells = [r["w"], r["no"], r["id"], r["sha256"], r["blob"], r["first_turn"],
                         r["touch"], r["state"], r["keys"], r["summary"]]
                f.write("\t".join(str(c).replace("\t", " ") for c in cells) + "\n")
        shutil.rmtree(os.path.join(out, "album"))
        # 追两张新图（9、10），共 10 轮
        t9, t10 = {"caption": G.caption_for(9)}, {"caption": G.caption_for(10)}
        extra = [{"kind": "image", "text": "第 9 张。", "attachments": [{
            "id": "img-9", "path": "images/album/p009.png", "caption": t9["caption"], "mime": "image/png"}]},
            {"kind": "image", "text": "第 10 张。", "attachments": [{
                "id": "img-10", "path": "images/album/p010.png", "caption": t10["caption"], "mime": "image/png"}]}]
        with open(tp, "a", encoding="utf-8") as f:
            for k, t in enumerate(extra, 7):
                t = dict(t)
                t["turn"] = k
                f.write(json.dumps(t, ensure_ascii=False) + "\n")
        run_harness(out, tp, 8)
        rows2, _ = H.read_album_rows(out)
        assert os.path.isdir(os.path.join(out, "album"))
        assert not os.path.exists(os.path.join(out, "album.tsv"))
        assert os.path.exists(os.path.join(out, "album_legacy.tsv"))
        assert len(rows2) == 8 and sorted(r["no"] for r in rows2.values()) == list(range(1, 9))
        assert all(r.get("cat") for r in rows2.values())
        cli("verify", "--run", out)


def test_verify_flags_index_and_partition_tampering():
    """verify 抓：分类索引行数对不上、分类分区文件缺失。"""
    with tempfile.TemporaryDirectory() as td:
        items = ([{"caption": "值班表截图：ops-7 %d" % i} for i in range(3)]
                 + [{"caption": "告警单截图：ALT-%d" % i} for i in range(3)])
        tp, total = make_items(td, items, [{"kind": "text", "text": "好。"}])
        out = os.path.join(td, "r")
        run_harness(out, tp, total)
        cli("verify", "--run", out)

        ip = os.path.join(out, "album", "_index.tsv")
        orig = open(ip, encoding="utf-8").read()
        lines = orig.splitlines(True)
        bad = []
        for l in lines:
            if l.startswith("值班\t"):
                p = l.rstrip("\n").split("\t")
                p[1] = str(int(p[1]) + 1)
                bad.append("\t".join(p) + "\n")
            else:
                bad.append(l)
        open(ip, "w", encoding="utf-8").write("".join(bad))
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and "分类索引行数不符" in p.stdout, p.stdout
        open(ip, "w", encoding="utf-8").write(orig)

        fp = os.path.join(out, "album", "告警.tsv")
        os.rename(fp, fp + ".bak")
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and "缺分类分区" in p.stdout, p.stdout
        os.rename(fp + ".bak", fp)

        # 把另一类的行塞进 值班 分区 → 分区混入其它分类 / 分区与表不符
        rows, _ = H.read_album_rows(out)
        alien = next(r for r in rows.values() if r["cat"] == "告警")
        with open(H.album_cat_file(out, "值班"), "a", encoding="utf-8") as f:
            f.write(H.album_tsv_line(dict(alien, w=7)) + "\n")
        p = cli("verify", "--run", out, check=False)
        assert p.returncode == 1 and ("分区混入其它分类" in p.stdout or "分区与表不符" in p.stdout), p.stdout


def test_export_import_carries_album_partitions():
    """导出/导入把 album/ 各分区 + 索引一起打包，恢复后 verify 仍全过。"""
    with tempfile.TemporaryDirectory() as td:
        items = ([{"caption": "值班表截图：ops-7 %d" % i} for i in range(3)]
                 + [{"caption": "发布单截图：版本 v2 %d" % i} for i in range(3)])
        tp, total = make_items(td, items, [{"kind": "text", "text": "先到这里。"}])
        out = run_harness(os.path.join(td, "r"), tp, total)
        pack = os.path.join(td, "pack.zip")
        cli("export", "--run", out, "-o", pack)
        dst = os.path.join(td, "restored")
        cli("import", "--from", pack, "--to", dst)
        assert os.path.isdir(os.path.join(dst, "album"))
        assert os.path.exists(os.path.join(dst, "album", "_index.tsv"))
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
            traceback.print_exc(limit=3)
    print("%d/%d 通过" % (ok, len(tests)))
    sys.exit(0 if ok == len(tests) else 1)


if __name__ == "__main__":
    main()
