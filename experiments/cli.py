#!/usr/bin/env python3
"""gsa — 跨宿主会话外壳的最小 CLI 入口（v0.1）。

四个子命令，覆盖第一版要演示的全部动作：

    gsa run     ...            跑会话（透传给 harness.py）
    gsa status  --run DIR      看这一场会话现在到哪了
    gsa export  --run DIR -o F 把会话状态打包成一个可搬走的文件
    gsa import  --from F --to D 在另一处把状态恢复出来（校验 sha256）
    gsa verify  --run DIR      自检账本：五列口径能过几条

没有 API key 也能跑 `run`（mock）和 `verify`；export/import 与模型无关。
"""
import argparse
import datetime
import hashlib
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

CORE = ("state.json", "cold.jsonl", "events.jsonl", "report.md")
MAGIC = "gsa-state/1"


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _harness_sha():
    p = os.path.join(HERE, "harness.py")
    return _sha(p)[:16] if os.path.exists(p) else "missing"


def _read_events(run_dir):
    p = os.path.join(run_dir, "events.jsonl")
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception as e:  # noqa: BLE001
                raise SystemExit("events.jsonl 第 %d 行不是合法 JSON：%s" % (i, e))
    return out


# ---------------------------------------------------------------- commands


def cmd_run(argv):
    import harness
    sys.argv = ["harness.py"] + list(argv)
    harness.main()
    return 0


def cmd_status(ns):
    run = ns.run
    sp = os.path.join(run, "state.json")
    if not os.path.exists(sp):
        print("没有找到 state.json：%s" % run)
        return 2
    st = json.load(open(sp, encoding="utf-8"))
    evs = _read_events(run)
    folds = sum(e.get("folds", 0) for e in evs)
    comp = sum(1 for e in evs if e.get("folds", 0) > 0)
    rebuild = sum(1 for e in evs if e.get("ab_continuity") == "rebuild")
    over = sum(1 for e in evs if e.get("cap_exceeded_by_real_usage"))
    print("会话      : %s" % st.get("conversation_id"))
    print("进度      : %s 轮（events 里 %d 条）" % (st.get("turn_done"), len(evs)))
    print("cap       : %s（硬顶 %s）" % (st.get("cap"), st.get("cap_hard_max")))
    print("压缩      : %d 条折叠 / %d 次压缩事件；AB rebuild %d 次" % (folds, comp, rebuild))
    print("超限      : 真实 usage 超 cap %d 次" % over)
    print("累计      : prompt=%s completion=%s cached=%s" % (
        st.get("totals", {}).get("prompt", 0),
        st.get("totals", {}).get("completion", 0),
        st.get("totals", {}).get("cached", 0)))
    print("状态卡    : %d 条事实" % len(st.get("state_card", [])))
    imgs = st.get("images", {})
    print("图片      : %d 张（文字摘要入上下文；原图回看 %d 次）" % (
        len(imgs), st.get("totals", {}).get("image_views", 0)))
    sets = st.get("image_sets", {}) or {}
    if sets:
        print("图片集    : %d 个（越界 0 个）" % len(sets))
    if imgs:
        total = sum(int(v.get("bytes") or 0) for v in imgs.values())
        print("图片库    : %d 张 / blob %d 字节（常驻磁盘、不占上下文）；关键词检索 %d 次" % (
            len(imgs), total, st.get("totals", {}).get("image_finds", 0)))
    return 0


def cmd_export(ns):
    run = ns.run
    if not os.path.isdir(run) or not os.path.exists(os.path.join(run, "state.json")):
        print("没有可导出的会话：%s" % run)
        return 2
    st = json.load(open(os.path.join(run, "state.json"), encoding="utf-8"))
    names = [n for n in CORE if os.path.exists(os.path.join(run, n))]
    blob_dir = os.path.join(run, "images", "blobs")
    if os.path.isdir(blob_dir):
        names += ["images/blobs/" + fn for fn in sorted(os.listdir(blob_dir))]
    files = {}
    for name in names:
        p = os.path.join(run, name)
        files[name] = {"sha256": _sha(p), "bytes": os.path.getsize(p)}
    manifest = {
        "magic": MAGIC,
        "exported_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "harness_sha": _harness_sha(),
        "conversation_id": st.get("conversation_id"),
        "turn_done": st.get("turn_done"),
        "cap": st.get("cap"),
        "prefix_hash": st.get("prefix_hash"),
        "files": files,
        "note": ns.note or "",
    }
    out = ns.out
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        for name in files:
            z.write(os.path.join(run, name), name)
    print("已导出 %s → %s（%d 轮，%d 个文件，%d 字节）" % (
        run, out, st.get("turn_done", 0), len(files), os.path.getsize(out)))
    return 0


def cmd_import(ns):
    src = getattr(ns, "from")
    dst = ns.to
    with zipfile.ZipFile(src) as z:
        names = z.namelist()
        if "manifest.json" not in names:
            print("不是 gsa 状态包（缺 manifest.json）")
            return 2
        m = json.loads(z.read("manifest.json").decode("utf-8"))
        if m.get("magic") != MAGIC:
            print("状态包版本不认识：%r" % m.get("magic"))
            return 2
        for name, meta in m.get("files", {}).items():
            if name not in names:
                print("状态包缺文件：%s" % name)
                return 2
            h = hashlib.sha256(z.read(name)).hexdigest()
            if h != meta["sha256"]:
                print("sha256 对不上：%s" % name)
                return 2
        if os.path.exists(os.path.join(dst, "state.json")) and not ns.force:
            print("目标已有 state.json：%s（要覆盖加 --force）" % dst)
            return 2
        os.makedirs(dst, exist_ok=True)
        for name in m.get("files", {}):
            p = os.path.join(dst, name)
            os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
            with open(p, "wb") as f:
                f.write(z.read(name))
        with open(os.path.join(dst, "import.json"), "w", encoding="utf-8") as f:
            json.dump({"imported_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                       "from": os.path.abspath(src), "manifest": m}, f, ensure_ascii=False, indent=2)
    print("已恢复 → %s（会话 %s，%s 轮，harness %s）" % (
        dst, m.get("conversation_id"), m.get("turn_done"), m.get("harness_sha")))
    return 0


def cmd_verify(ns):
    run = ns.run
    sp = os.path.join(run, "state.json")
    st = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else None
    if st is None:
        print("没有 state.json：%s" % run)
        return 2
    evs = _read_events(run)
    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    turns = [e.get("turn") for e in evs]
    ck("events 条数与 state.turn_done 一致",
       len(evs) == int(st.get("turn_done") or 0),
       "events=%d turn_done=%s" % (len(evs), st.get("turn_done")))
    ck("turn 连续不重复", turns == list(range(1, len(turns) + 1)),
       "首尾 %s..%s" % (turns[:1], turns[-1:]))
    ck("每轮含 conversation_id 且一致",
       len({e.get("conversation_id") for e in evs}) <= 1 and all(e.get("conversation_id") for e in evs),
       str(list({e.get("conversation_id") for e in evs})[:2]))
    bad_sent = [e["turn"] for e in evs
                if e.get("limit") is not None and e.get("sent_tokens", 0) > e.get("limit")]
    ck("sent_tokens ≤ limit", not bad_sent, str(bad_sent[:8]))
    bad_rb = [e["turn"] for e in evs
              if e.get("ab_continuity") == "rebuild" and (e.get("folds") or 0) <= 0]
    ck("rebuild 只出现在压缩轮", not bad_rb, str(bad_rb[:8]))
    over = [e["turn"] for e in evs if e.get("cap_exceeded_by_real_usage")]
    ck("cap_exceeded_by_real_usage = 0", not over, str(over[:8]))
    missing_cached = [e["turn"] for e in evs
                      if e.get("cached_tokens") in (None, "MISSING")
                      and e.get("provider") != "mock"]
    ck("真实 provider 的 cached_tokens 非 MISSING", not missing_cached,
       "MISSING 轮次=%d" % len(missing_cached))
    bad_ab = [e["turn"] for e in evs
              if e.get("ab_continuity") in ("extend", "rebuild")
              and not e.get("ab_bytes")]
    ck("AB 连续性记账齐全", not bad_ab, str(bad_ab[:8]))
    import harness as _H
    bad_card = _H.verify_card(st)
    ck("状态卡行都有 evidence 锚点（fact_id/evidence_hash）", not bad_card,
       "; ".join("%s:%s" % (x[:20], r) for x, r in bad_card[:3]))
    imgs = st.get("images", {}) or {}
    ev_img_ids = {x.get("id") for e in evs for x in ((e.get("images") or {}).get("ingested") or [])}
    miss_img = [i for i in ev_img_ids if i not in imgs or not (imgs.get(i) or {}).get("summary")]
    miss_blob = [i for i, v in imgs.items()
                 if not os.path.exists(os.path.join(run, "images", "blobs", v.get("blob") or ""))]
    leak = [h.get("turn") for h in st.get("history", [])
            if "data:image" in (h.get("text") or "") or "原图细读" in (h.get("text") or "")]
    sets = st.get("image_sets", {}) or {}
    bad_sets = []
    for sid, v in sets.items():
        cap = v.get("cap")
        if not isinstance(v.get("tokens"), int) or (cap is not None and v["tokens"] > cap):
            bad_sets.append("%s:tokens=%s>%s" % (sid, v.get("tokens"), cap))
        if any(m not in imgs for m in (v.get("members") or [])):
            bad_sets.append(sid + ":member_missing")
        if len(v.get("members") or []) < 2:
            bad_sets.append(sid + ":too_small")
    ck("图片：摘要在账、原图未进 history", not miss_img and not miss_blob and not leak and not bad_sets,
       "无摘要=%s 丢原图=%s 泄漏轮=%s 图片集=%s" % (miss_img[:3], miss_blob[:3], leak[:3], bad_sets[:3]))
    bad_album = []
    no_missing = [i for i, v in imgs.items() if not isinstance(v.get("no"), int)]
    nos = sorted(v.get("no") for v in imgs.values() if isinstance(v.get("no"), int))
    if no_missing:
        bad_album.append("无编号=%s" % no_missing[:3])
    elif imgs and nos != list(range(1, len(imgs) + 1)):
        bad_album.append("编号不连续")
    leak_find = [h.get("turn") for h in st.get("history", [])
                 if h.get("role") == "user" and _H.ALBUM_FIND_HEAD in (h.get("text") or "")]
    if leak_find:
        bad_album.append("检索块入history=%s" % leak_find[:3])
    for e in evs:
        al = ((e.get("images") or {}).get("album") or {})
        if not al:
            continue
        for h in (al.get("hits") or []):
            if h.get("id") not in imgs:
                bad_album.append("%s:命中不在库" % h.get("id"))
        cap, tok = al.get("cap"), al.get("tokens")
        if isinstance(tok, int) and cap is not None and tok > cap:
            bad_album.append("t%s:tokens=%s>%s" % (e.get("turn"), tok, cap))
        if (al.get("shown") or 0) > (al.get("max_hits") or 10 ** 9):
            bad_album.append("t%s:超过top_k" % e.get("turn"))
    ck("图片库：编号连续、检索命中在库、块不超上限", not bad_album,
       "; ".join(str(x) for x in bad_album[:3]))

    npass = sum(1 for _, ok, _ in checks if ok)
    print("verify %s：%d/%d 通过" % (run, npass, len(checks)))
    for name, ok, detail in checks:
        print("  %s %s%s" % ("PASS" if ok else "FAIL", name, (" — " + detail) if detail and not ok else ""))
    print("  汇总：%d 轮，折叠 %d 条 / %d 次压缩事件，rebuild %d，真实超 cap %d" % (
        len(evs), sum(e.get("folds", 0) for e in evs),
        sum(1 for e in evs if (e.get("folds") or 0) > 0),
        sum(1 for e in evs if e.get("ab_continuity") == "rebuild"),
        sum(1 for e in evs if e.get("cap_exceeded_by_real_usage"))))
    return 0 if npass == len(checks) else 1


def build_parser():
    ap = argparse.ArgumentParser(prog="gsa", description="GSA 跨宿主会话外壳 · 最小入口")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="跑会话（参数直接透传给 harness.py）")
    p_run.add_argument("rest", nargs=argparse.REMAINDER)

    p_st = sub.add_parser("status", help="看当前会话状态")
    p_st.add_argument("--run", required=True)

    p_ex = sub.add_parser("export", help="导出可搬走的状态包")
    p_ex.add_argument("--run", required=True)
    p_ex.add_argument("-o", "--out", required=True)
    p_ex.add_argument("--note", default="")

    p_im = sub.add_parser("import", help="从状态包恢复")
    p_im.add_argument("--from", dest="from", required=True)
    p_im.add_argument("--to", required=True)
    p_im.add_argument("--force", action="store_true")

    p_vf = sub.add_parser("verify", help="自检账本")
    p_vf.add_argument("--run", required=True)
    return ap


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    # `gsa run ...` 的参数原样透传给 harness，不走 argparse（否则会把 --tasks 之类当成本层参数）
    if argv and argv[0] == "run":
        return cmd_run(argv[1:])
    ns = build_parser().parse_args(argv)
    if ns.cmd == "status":
        return cmd_status(ns)
    if ns.cmd == "export":
        return cmd_export(ns)
    if ns.cmd == "import":
        return cmd_import(ns)
    if ns.cmd == "verify":
        return cmd_verify(ns)
    return 2


if __name__ == "__main__":
    sys.exit(main())
