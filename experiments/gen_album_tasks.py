#!/usr/bin/env python3
"""生成长期图片库场景：N 张图分 N 轮陆续上传，再用 image_find 检索旧图。

用法:
  python3 gen_album_tasks.py --out data [--n 120]
产物:
  data/images/album/p001.png ... p<N>.png   小图（纯 python 写 PNG，无依赖，~150 字节/张）
  data/album_tasks.jsonl                    1..N 每轮 1 张图；N+1..N+4 四次检索；N+5 回看原图；N+6 结束

检索轮（v1.5 image_find）:
  N+1  query="AB-097"      精确编号（命中 img-97）
  N+2  query="#42"         按图库流水号精确命中（img-42）
  N+3  query="回滚窗口 48h" 关键词，多张都带这几个词 → 看 top-k 截断
  N+4  query="火星探测计划" 库里没有 → missed
任务字段:
  image_find: {kind: "image_find", text, query?, cat?, mode?}   text 里写自然语言，query 省略时用 text 检索
  v1.7 分类：mode="cats" 只取分类目录；cat="<类>" 只查/只列该类；不带 cat 为全库检索（带分布）
"""
import argparse, json, os, struct, zlib

KINDS = ["监控面板", "发布单", "值班表", "告警单", "回滚单", "发布检查单"]
EXTRAS = ["回滚窗口 48h", "主值班 ops-7", "版本 v2.3.1", "状态 待审批",
          "备份 ops-9", "告警编号 ALT-77", "灰度批次 12", "备份窗口 11-30"]


def caption_for(i):
    return "%s截图：编号 AB-%03d，%s，登记于第 %d 批" % (
        KINDS[(i - 1) % len(KINDS)], i, EXTRAS[(i - 1) % len(EXTRAS)], i)


def write_png(path, i, w=180, h=60):
    """纯 python 小 PNG：底色随 i 变，保证每张 sha256 不同、文件小。"""
    r, g, b = 120 + (i * 7) % 120, 120 + (i * 11) % 120, 120 + (i * 13) % 120
    raw = b"".join(b"\x00" + bytes([r, g, b] * w) for _ in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def build_tasks(n, probe_purged=False):
    tasks = []
    for i in range(1, n + 1):
        tasks.append({"turn": i, "kind": "image",
                      "text": "第 %d 张截图传上来，登记要点。" % i,
                      "attachments": [{"id": "img-%d" % i, "path": "images/album/p%03d.png" % i,
                                       "caption": caption_for(i), "mime": "image/png"}]})
    t = n
    tasks.append({"turn": t + 1, "kind": "image_find", "query": "AB-097",
                  "text": "帮我找一下 AB-097 那张截图。"})
    tasks.append({"turn": t + 2, "kind": "image_find", "query": "#42",
                  "text": "图库里第 42 张是什么？"})
    tasks.append({"turn": t + 3, "kind": "image_find", "query": "回滚窗口 48h",
                  "text": "回滚窗口 48h 的截图都有哪些？"})
    tasks.append({"turn": t + 4, "kind": "image_find", "query": "火星探测计划",
                  "text": "找一下火星探测计划相关的图。"})
    tasks.append({"turn": t + 5, "kind": "image_probe", "image_id": "img-97",
                  "text": "看一下 AB-097 那张原图，状态是什么？",
                  "image_detail": "AB-097 原图：状态 待审批，处理人 ops-9"})
    tasks.append({"turn": t + 6, "kind": "text", "text": "好，先到这里。"})
    if probe_purged:
        # 原图已被 GC 的第 1 张：不读原图，按语义表那一行转述
        tasks.append({"turn": t + 7, "kind": "image_probe", "image_id": "img-1",
                      "text": "第一张 AB-001 呢？原图还在就看一下，不在就按表里的记录说。",
                      "image_detail": "AB-001 原图：编号 AB-001，第 1 批"})
    return tasks


def build_cats_tasks(n):
    """v1.7 分类目录场景：n 张图 + 分类目录 / 类内检索 / 类内列表 / 全库检索(分布) / 回看 / 结束。"""
    tasks = []
    for i in range(1, n + 1):
        tasks.append({"turn": i, "kind": "image",
                      "text": "第 %d 张截图传上来，登记要点。" % i,
                      "attachments": [{"id": "img-%d" % i, "path": "images/album/p%03d.png" % i,
                                       "caption": caption_for(i), "mime": "image/png"}]})
    t = n
    tasks.append({"turn": t + 1, "kind": "image_find", "mode": "cats", "query": "",
                  "text": "图库里都有哪些分类？先看看分类目录。"})
    tasks.append({"turn": t + 2, "kind": "image_find", "cat": "值班", "query": "值班",
                  "text": "值班类里找带“值班”的图。"})
    tasks.append({"turn": t + 3, "kind": "image_find", "cat": "发布", "query": "回滚窗口 48h",
                  "text": "发布类里找 48h 回滚窗口的图。"})
    tasks.append({"turn": t + 4, "kind": "image_find", "cat": "告警", "query": "",
                  "text": "告警类最近几张是什么？"})
    tasks.append({"turn": t + 5, "kind": "image_find", "query": "回滚窗口 48h",
                  "text": "全库找 48h 回滚窗口的图（先看分布）。"})
    tasks.append({"turn": t + 6, "kind": "image_probe", "image_id": "img-97",
                  "text": "看一下 AB-097 那张原图，状态是什么？",
                  "image_detail": "AB-097 原图：状态 待审批，处理人 ops-9"})
    tasks.append({"turn": t + 7, "kind": "text", "text": "好，先到这里。"})
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--probe-purged", action="store_true",
                    help="末尾加一轮对第 1 张（预期已被 GC）的 image_probe，写成 album_gc_tasks.jsonl")
    ap.add_argument("--cats", action="store_true",
                    help="生成 v1.7 分类目录/按类查询场景，写成 album_cats_tasks.jsonl")
    a = ap.parse_args()
    img_dir = os.path.join(a.out, "images", "album")
    os.makedirs(img_dir, exist_ok=True)
    for i in range(1, a.n + 1):
        write_png(os.path.join(img_dir, "p%03d.png" % i), i)
    if a.cats:
        tasks = build_cats_tasks(a.n)
        p = os.path.join(a.out, "album_cats_tasks.jsonl")
    else:
        tasks = build_tasks(a.n, a.probe_purged)
        p = os.path.join(a.out, "album_gc_tasks.jsonl" if a.probe_purged else "album_tasks.jsonl")
    with open(p, "w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print("wrote %s (%d turns: %d images + 4 finds + 1 probe + 1 text) -> %s" % (
        p, len(tasks), a.n, img_dir))


if __name__ == "__main__":
    main()
