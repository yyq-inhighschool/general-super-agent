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
    import harness as _H
    rows, _lines = _H.read_album_rows(run)
    al = st.get("album") or {}
    print("图片      : %d 张（语义表在盘、不进上下文；原图回看 %d 次，按表转述 %d 次）" % (
        len(rows) if rows else len(imgs), st.get("totals", {}).get("image_views", 0),
        st.get("totals", {}).get("image_table_views", 0)))
    sets = st.get("image_sets", {}) or {}
    if sets:
        print("图片集    : 保留 %d 个 / 共 %d 个（越界 0 个）" % (
            len(sets), st.get("totals", {}).get("image_sets", len(sets))))
    if rows:
        mode = al.get("purge_mode") or "delete"
        print("图库表    : %d 行（hot %d / cold %d / purged %d），热区 %d 张，原图缓存 %s 字节（≤ %s 张），"
              "已清理 %s 张 / 释放 %s 字节（%s%s），表压实 %s 次" % (
                  len(rows), al.get("hot", 0), al.get("cold", 0), al.get("purged", 0), len(imgs),
                  al.get("blob_bytes", 0), al.get("keep_blobs", "?"),
                  al.get("purged_total", 0), al.get("freed_bytes", 0), mode,
                  ("；归档 %s 字节" % al.get("archive_bytes", 0)) if mode == "archive" else "",
                  al.get("compactions", 0)))
        print("图库检索  : 关键词检索 %d 次%s" % (
            st.get("totals", {}).get("image_finds", 0),
            ("，分类目录 %d 次" % st.get("totals", {}).get("image_find_cats", 0))
            if st.get("totals", {}).get("image_find_cats") else ""))
        if al.get("cats"):
            cc = " / ".join("%s %d" % (k, v.get("rows", 0)) for k, v in
                            sorted(al["cats"].items(), key=lambda x: (-x[1].get("rows", 0), x[0])))
            print("图库分类  : %d 类（%s）—— 每类一个分区文件，读取按类只开一个" % (
                al.get("cats_total", len(al["cats"])), cc))
    return 0


def cmd_export(ns):
    run = ns.run
    if not os.path.isdir(run) or not os.path.exists(os.path.join(run, "state.json")):
        print("没有可导出的会话：%s" % run)
        return 2
    st = json.load(open(os.path.join(run, "state.json"), encoding="utf-8"))
    names = [n for n in CORE if os.path.exists(os.path.join(run, n))]
    if os.path.exists(os.path.join(run, "album.tsv")):
        names.append("album.tsv")
    album_dir = os.path.join(run, "album")
    if os.path.isdir(album_dir):
        names += ["album/" + fn for fn in sorted(os.listdir(album_dir))
                  if os.path.isfile(os.path.join(album_dir, fn)) and not fn.endswith(".tmp")]
    for sub in ("blobs", "archive"):
        blob_dir = os.path.join(run, "images", sub)
        if os.path.isdir(blob_dir):
            names += ["images/%s/%s" % (sub, fn) for fn in sorted(os.listdir(blob_dir))
                      if not fn.endswith(".tmp")]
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


def _safe_member(name):
    """状态包里的文件成员只许是包内相对路径，拒绝绝对路径与 .. 穿越。"""
    if not isinstance(name, str) or not name or os.path.isabs(name) or "\\" in name:
        return False
    return all(part not in ("", ".", "..") for part in name.split("/"))


def _clean_managed(dst):
    """导入前清掉目标里受本工具管理的旧文件，避免 --force 覆盖后残留幽灵表行/原图。"""
    for n in CORE + ("album.tsv", "recovery.jsonl"):
        p = os.path.join(dst, n)
        if os.path.isfile(p):
            os.remove(p)
    for sub in ("album", "images/blobs", "images/archive"):
        d = os.path.join(dst, sub)
        if not os.path.isdir(d):
            continue
        for root, dirs, files in os.walk(d, topdown=False):
            for fn in files:
                os.remove(os.path.join(root, fn))
            for dn in dirs:
                os.rmdir(os.path.join(root, dn))
        if not os.listdir(d):
            os.rmdir(d)                               # 空 album/ 会触发 verify「缺分类索引」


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
        files = m.get("files", {})
        if not isinstance(files, dict) or not all(_safe_member(n) for n in files):
            print("状态包含非法文件路径（拒绝路径穿越）")
            return 2
        for name, meta in files.items():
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
        _clean_managed(dst)
        for name in files:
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
    import harness as _H
    all_evs = _read_events(run)
    blocks = [e for e in all_evs if _H.is_block_event(e)]
    evs = [e for e in all_evs if not _H.is_block_event(e)]
    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    turns = [e.get("turn") for e in evs]
    cold_path = os.path.join(run, "cold.jsonl")
    ncold = sum(1 for l in open(cold_path, encoding="utf-8") if l.strip()) if os.path.exists(cold_path) else 0
    nfolds = int((st.get("totals") or {}).get("folds") or 0)
    done = int(st.get("turn_done") or 0)
    convs = {e.get("conversation_id") for e in evs}
    bad_blocks = [e.get("turn") for e in blocks
                  if not (1 <= int(e.get("turn") or 0) <= done + 1)
                  or e.get("conversation_id") not in (convs or {st.get("conversation_id")})]
    ck("events/cold 与 state 计数一致（停发事件单独记账且字段完整）",
       len(evs) == done and ncold == nfolds and not bad_blocks
       and all(e.get("conversation_id") and e.get("provider") and e.get("reason") for e in blocks),
       "events=%d turn_done=%s cold=%d folds=%d blocks=%d bad_blocks=%s" % (
           len(evs), st.get("turn_done"), ncold, nfolds, len(blocks), bad_blocks[:5]))
    # ── 补盲区（2026-01-01 外部体检 P0-2）：card_mode / 指针 / 回落 ──
    cm = st.get("card_mode") or "inline"          # 老快照无此字段，按 inline 兼容
    ck("card_mode 落盘且取值合法（缺失按 inline 兼容）",
       cm in ("inline", "lazy"), "card_mode=%s" % cm)
    try:
        ptr = _H.render_pointer(["CANARY-A: 占位"])
        ck("懒注入指针不与 recall 打架（须含「已随附或已回查」）",
           "已随附或已回查" in ptr, ptr[:60])
    except Exception as ex:                                    # noqa: BLE001
        ck("懒注入指针不与 recall 打架（须含「已随附或已回查」）", False, str(ex))
    if cm == "lazy":
        bad_miss = []
        for e in evs:
            rc = e.get("recall") or {}
            if not rc.get("called"):
                continue
            pr = e.get("probe") or {}
            for cid in (rc.get("missed") or []):
                if pr.get(cid, {}).get("in_state_card"):
                    bad_miss.append((e.get("turn"), cid))
        ck("lazy：卡里已有的事实不得 missed（回落到状态卡生效）",
           not bad_miss, str(bad_miss[:5]))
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
    # 重启/导入后的首个提交轮：前缀必须续上（turn>1 时 extend；本轮真有压缩才允许 rebuild），prefix_hash 与 state 一致
    by_ep = {}
    for e in evs:
        if e.get("run_epoch") is not None:
            by_ep.setdefault(int(e["run_epoch"]), []).append(e)
    bad_ep = []
    if by_ep:
        eps = sorted(by_ep)
        if eps != list(range(1, len(eps) + 1)):
            bad_ep.append("epochs=%s" % eps)
        for ep in eps:
            first = min(by_ep[ep], key=lambda x: int(x.get("turn") or 0))
            if int(first.get("turn") or 0) <= 1:
                if first.get("ab_continuity") != "first":
                    bad_ep.append("ep%d:t%s %s!=first" % (ep, first.get("turn"), first.get("ab_continuity")))
                continue
            if first.get("prefix_hash") != st.get("prefix_hash"):
                bad_ep.append("ep%d:t%s prefix_hash" % (ep, first.get("turn")))
            want = "rebuild" if int(first.get("folds") or 0) > 0 else "extend"
            if first.get("ab_continuity") != want:
                bad_ep.append("ep%d:t%s %s!=%s" % (ep, first.get("turn"), first.get("ab_continuity"), want))
    ck("AB 连续性记账齐全（重启/导入首轮 extend 且前缀 hash 一致）",
       not bad_ab and not bad_ep, str((bad_ab + bad_ep)[:8]))
    bad_card = _H.verify_card(st)
    ck("状态卡行都有 evidence 锚点（fact_id/evidence_hash）", not bad_card,
       "; ".join("%s:%s" % (x[:20], r) for x, r in bad_card[:3]))
    imgs = st.get("images", {}) or {}
    ev_img_ids = {x.get("id") for e in evs for x in ((e.get("images") or {}).get("ingested") or [])}
    rows, _lines = _H.read_album_rows(run)
    miss_img = [i for i in ev_img_ids if i not in rows or not (rows.get(i) or {}).get("summary")]
    miss_img += [i for i, v in imgs.items() if not (v.get("summary") or "")]
    leak = [h.get("turn") for h in st.get("history", [])
            if "data:image" in (h.get("text") or "") or "原图细读" in (h.get("text") or "")
            or "语义表转述" in (h.get("text") or "")]
    sets = st.get("image_sets", {}) or {}
    bad_sets = []
    for sid, v in sets.items():
        cap = v.get("cap")
        if not isinstance(v.get("tokens"), int) or (cap is not None and v["tokens"] > cap):
            bad_sets.append("%s:tokens=%s>%s" % (sid, v.get("tokens"), cap))
        if any(m not in rows for m in (v.get("members") or [])):
            bad_sets.append(sid + ":member_missing")
        if len(v.get("members") or []) < 2:
            bad_sets.append(sid + ":too_small")
    ck("图片：摘要在账、原图未进 history", not miss_img and not leak and not bad_sets,
       "无摘要=%s 泄漏轮=%s 图片集=%s" % (miss_img[:3], leak[:3], bad_sets[:3]))
    bad_album = []
    no_missing = [i for i, v in rows.items() if not isinstance(v.get("no"), int)]
    nos = sorted(v.get("no") for v in rows.values() if isinstance(v.get("no"), int))
    if no_missing:
        bad_album.append("无编号=%s" % no_missing[:3])
    elif rows and nos != list(range(1, len(rows) + 1)):
        bad_album.append("编号不连续")
    miss_blob = []
    album_state = st.get("album") or {}
    purge_mode = album_state.get("purge_mode") or "delete"
    arch_dir = os.path.join(run, "images", "archive")
    for iid, r in rows.items():
        exists = os.path.exists(os.path.join(run, "images", "blobs", r.get("blob") or ""))
        if r.get("state") == "purged":
            if exists:
                bad_album.append("%s:已清理但原图还在原图缓存" % iid)
            elif purge_mode == "archive" and not os.path.exists(os.path.join(arch_dir, r.get("blob") or "")):
                bad_album.append("%s:归档模式但归档里没有原图" % iid)
        elif not exists:
            miss_blob.append(iid)
    for iid, v in imgs.items():                    # 热区 ⊆ 表、编号一致、原图在盘
        r = rows.get(iid)
        if r is None:
            bad_album.append("热区不在表=%s" % iid)
        elif v.get("no") != r.get("no"):
            bad_album.append("编号不连续(热区 %s:%s≠%s)" % (iid, v.get("no"), r.get("no")))
            break
        if not os.path.exists(os.path.join(run, "images", "blobs", v.get("blob") or "")):
            miss_blob.append(iid)
    if miss_blob:
        bad_album.append("丢原图=%s" % miss_blob[:3])
    al = st.get("album") or {}
    if al:
        if isinstance(al.get("hot_max"), int) and len(imgs) > al["hot_max"]:
            bad_album.append("热区超限 %d>%d" % (len(imgs), al["hot_max"]))
        nblob = sum(1 for r in rows.values() if r.get("state") != "purged")
        if isinstance(al.get("keep_blobs"), int) and nblob > al["keep_blobs"]:
            bad_album.append("原图超限 %d>%d" % (nblob, al["keep_blobs"]))
        if isinstance(al.get("rows"), int) and al["rows"] != len(rows):
            bad_album.append("表行数不符 state=%s 表=%s" % (al.get("rows"), len(rows)))
    leak_find = [h.get("turn") for h in st.get("history", [])
                 if h.get("role") == "user" and (_H.ALBUM_FIND_HEAD in (h.get("text") or "")
                                                or _H.ALBUM_CAT_HEAD in (h.get("text") or ""))]
    if leak_find:
        bad_album.append("检索块入history=%s" % leak_find[:3])
    miss_cat = [i for i, r in rows.items() if not r.get("cat")]
    if miss_cat:
        bad_album.append("无分类=%s" % miss_cat[:3])
    album_dir = os.path.join(run, "album")
    blob_dir = os.path.join(run, "images", "blobs")
    ref_blobs = {r.get("blob") for r in rows.values() if r.get("blob")}
    orphans = sorted(fn for fn in (os.listdir(blob_dir) if os.path.isdir(blob_dir) else [])
                     if not fn.endswith(".tmp") and fn not in ref_blobs)
    if orphans:
        bad_album.append("未记账原图=%s" % orphans[:3])
    if isinstance(al.get("lines"), int) and os.path.isdir(album_dir):
        disk_lines = sum(1 for fn in sorted(os.listdir(album_dir))
                         if fn.endswith(".tsv") and fn != _H.ALBUM_INDEX
                         for l in open(os.path.join(album_dir, fn), encoding="utf-8")
                         if l.strip() and not l.startswith("#"))
        if al["lines"] != disk_lines:
            bad_album.append("表行数不符 state.lines=%s 分区=%s" % (al["lines"], disk_lines))
    if os.path.isdir(album_dir):                       # v1.7 分区布局：索引/分区/表三者一致
        idx = _H.read_album_index(run)
        idx_map = {c["cat"]: c for c in idx}
        by_cat = {}
        for r in rows.values():
            c = r.get("cat")
            by_cat.setdefault(c, {}).setdefault(r.get("state"), 0)
            by_cat[c][r.get("state")] += 1
        if not idx:
            bad_album.append("缺分类索引")
        if set(idx_map) != set(by_cat):
            bad_album.append("索引类别与行不符")
        for cat, c in idx_map.items():
            real = by_cat.get(cat) or {}
            if sum(real.values()) != c.get("rows"):
                bad_album.append("分类索引行数不符 %s:%s≠%s" % (cat, c.get("rows"), sum(real.values())))
            for stt in ("hot", "cold", "purged"):
                if (real.get(stt) or 0) != (c.get(stt) or 0):
                    bad_album.append("分类索引状态不符 %s:%s" % (cat, stt))
            fp = _H.album_cat_file(run, cat)
            if not os.path.exists(fp):
                bad_album.append("缺分类分区=%s" % cat)
                continue
            part = _H.read_album_cat(run, cat, turn_done=st.get("turn_done"))
            want = {i for i, r in rows.items() if r.get("cat") == cat}
            if set(part) != want:
                bad_album.append("分区与表不符=%s" % cat)
            if any(r.get("cat") != cat for r in part.values()):
                bad_album.append("分区混入其它分类=%s" % cat)
    for e in evs:
        al_e = ((e.get("images") or {}).get("album") or {})
        if not al_e:
            continue
        for h in (al_e.get("hits") or []):
            if h.get("id") not in rows:
                bad_album.append("%s:命中不在库" % h.get("id"))
            elif al_e.get("cat") and rows[h["id"]].get("cat") != al_e["cat"]:
                bad_album.append("%s:命中不属于分类 %s" % (h.get("id"), al_e["cat"]))
        cap, tok = al_e.get("cap"), al_e.get("tokens")
        if isinstance(tok, int) and cap is not None and tok > cap:
            bad_album.append("t%s:tokens=%s>%s" % (e.get("turn"), tok, cap))
        if (al_e.get("shown") or 0) > (al_e.get("max_hits") or 10 ** 9):
            bad_album.append("t%s:超过top_k" % e.get("turn"))
    ck("图片库：语义表编号连续、热区/原图与表一致、检索不超限",
       not bad_album,
       "; ".join(str(x) for x in (sorted(bad_album, key=lambda x: 0 if "分类" in str(x) else 1))[:3]))

    npass = sum(1 for _, ok, _ in checks if ok)
    print("verify %s：%d/%d 通过" % (run, npass, len(checks)))
    for name, ok, detail in checks:
        print("  %s %s%s" % ("PASS" if ok else "FAIL", name, (" — " + detail) if detail and not ok else ""))
    print("  汇总：%d 轮，折叠 %d 条 / %d 次压缩事件，rebuild %d，真实超 cap %d，停发证据 %d 条" % (
        len(evs), sum(e.get("folds", 0) for e in evs),
        sum(1 for e in evs if (e.get("folds") or 0) > 0),
        sum(1 for e in evs if e.get("ab_continuity") == "rebuild"),
        sum(1 for e in evs if e.get("cap_exceeded_by_real_usage")), len(blocks)))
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
