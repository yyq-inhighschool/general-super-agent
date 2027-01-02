#!/usr/bin/env python3
"""LongMemEval 适配器 —— 把「题 + 历史会话」喂给 GSA，出答案与分数。

数据：hf-mirror.com/datasets/xiaowu0162/longmemeval-cleaned
      （HuggingFace 直连不通，用镜像）

用法：
    # 只跑 GSA 臂（压缩后作答）
    python3 run.py --limit 3 --arm gsa --provider openai

    # 跑基线（不压缩，全历史）对照
    python3 run.py --limit 3 --arm base --provider openai

    # 两个都跑 + 对比
    python3 run.py --limit 3 --arm both --provider openai

成本（oracle 变体，实测 ~21K tokens/题）：
    1 题 1 臂 ≈ 21K tok ≈ ¥0.017（MiMo 价目）
    3 题 2 臂 ≈ 126K tok ≈ ¥0.10

判据（阶段①只验管道，不看分数）：
    · 每题都要拿到非空 answer
    · GSA 臂的 sent 必须明显小于基线（折叠生效）
    · 不抛异常、usage 有值
"""
import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.abspath(os.path.join(HERE, "..", "..", "experiments"))
sys.path.insert(0, HARNESS)
import harness as H  # noqa: E402

DATA = os.path.join(HERE, "data", "longmemeval_oracle.json")


def load(n=None):
    """读数据集。缺失时报带下载指引的错 —— data/*.json 被 gitignore（15MB），
    干净克隆里一定没有，裸 FileNotFoundError 会让接手的人以为是代码坏了。"""
    if not os.path.exists(DATA):
        raise SystemExit(
            f"数据集缺失：{DATA}\n"
            f"  它被 gitignore（15MB），需自行下载：\n"
            f"  curl -sSL -o data/longmemeval_oracle.json \\\n"
            f"    'https://hf-mirror.com/datasets/xiaowu0162/longmemeval-cleaned/"
            f"resolve/main/longmemeval_oracle.json'\n"
            f"  （HuggingFace 直连不通，用 hf-mirror；详见本目录 README.md）")
    d = json.load(open(DATA, encoding="utf-8"))
    return d[:n] if n else d


def to_messages(inst):
    """haystack_sessions → DSH 形状的 messages（content 是 block 数组）"""
    msgs = []
    for sess in inst["haystack_sessions"]:
        for t in sess:
            txt = t.get("content") or ""
            if not txt:
                continue
            msgs.append({"role": t["role"],
                         "content": [{"type": "text", "text": txt}]})
    return msgs


def est_msgs(msgs):
    """DSH 形状消息的 token 估算（harness 只有 est(字符串)）。"""
    parts = []
    for m in msgs:
        c = m.get("content")
        if isinstance(c, list):
            parts.append("".join(b.get("text", "") for b in c if isinstance(b, dict)))
        else:
            parts.append(str(c or ""))
    return H.est("\n".join(parts))


def to_harness(msgs):
    """DSH 形状（content 块）→ harness 形状（text 字符串）。"""
    out = []
    for i, m in enumerate(msgs, 1):
        c = m.get("content")
        if isinstance(c, list):
            txt = "".join(b.get("text", "") for b in c if isinstance(b, dict))
        else:
            txt = str(c or "")
        # plan_fold → fold_line/ptr_for 需要 turn（拼 cold://t<turn>/<hash>）
        out.append({"turn": i, "role": m["role"], "text": txt})
    return out


def to_dsh(msgs):
    """harness 形状 → DSH 形状。"""
    return [{"role": m["role"],
             "content": [{"type": "text", "text": m.get("text", "")}]}
            for m in msgs]


def fold(msgs, budget_tokens):
    """用 harness 的 plan_fold 把历史压到 budget 内；返回 (DSH 形状 msgs, folds, sent)。"""
    if budget_tokens <= 0:
        return msgs, 0, est_msgs(msgs)
    h = to_harness(msgs)
    h2, card2, arch, folds, sent, overflow = H.plan_fold(
        h, [], 0, "", budget_tokens, seed_turns=set(),
        card_cap=2000, r_est=0)
    return to_dsh(h2), folds, sent


def ask(msgs, model, base_url, api_key, max_tokens=512, retries=4):
    """打一次 OpenAI 兼容接口，**带重试**（不经过 harness 的 run 循环）。

    2026-01-01 实测：150 次调用里 136 次撞 `NameResolutionError`（DNS 瞬断），
    一次不重试就全废。瞬断在网络抖动窗口里必然复现，所以这里必须重试。
    """
    import requests
    payload = H.openai_payload(model, msgs, max_tokens=max_tokens)
    last = None
    for attempt in range(retries + 1):
        try:
            r = requests.post(base_url.rstrip("/") + "/chat/completions",
                              timeout=180,
                              headers={"Authorization": "Bearer " + api_key},
                              json=payload)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                import time as _t
                _t.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            d = r.json()
            content = d["choices"][0]["message"].get("content")
            u = d.get("usage") or {}
            return (content if isinstance(content, str) else ""), u
        except Exception as e:                       # noqa: BLE001
            last = e
            if attempt < retries:
                import time as _t
                _t.sleep(1.5 * (attempt + 1))
                continue
            raise
    raise last if last else RuntimeError("ask 未返回")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--arm", default="gsa@4000,base",
                    help="逗号分隔的臂列表，形如 base,gsa@4000,gsa@12000")
    ap.add_argument("--provider", default="openai")
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--max-output", type=int, default=512)
    a = ap.parse_args()

    key, base_url, model = H.provider_env(a.provider)
    if not key:
        print("缺少 API key（--provider %s）" % a.provider)
        return 2

    os.makedirs(a.out, exist_ok=True)
    insts = load(a.limit)
    # 解析臂列表：base / gsa@<budget>
    arms = []
    for tok in [x.strip() for x in a.arm.split(",") if x.strip()]:
        if tok == "base":
            arms.append(("base", 0))
        elif tok.startswith("gsa"):
            b = int(tok.split("@")[1]) if "@" in tok else 4000
            arms.append((f"gsa{b}", b))
        else:
            raise SystemExit("未知臂: " + tok)
    rows = []
    t0 = time.time()
    for i, inst in enumerate(insts, 1):
        msgs = to_messages(inst)
        for arm, budget in arms:
            if arm.startswith("gsa"):
                m2, folds, sent = fold(list(msgs), budget)
            else:
                m2, folds, sent = list(msgs), 0, est_msgs(msgs)
            m2 = m2 + [{"role": "user",
                        "content": [{"type": "text", "text": inst["question"]}]}]
            try:
                ans, u = ask(m2, model, base_url, key, a.max_output)
                err = None
            except Exception as e:                       # noqa: BLE001
                ans, u, err = "", {}, str(e)[:200]
            row = {
                "i": i, "question_id": inst["question_id"],
                "question_type": inst["question_type"], "arm": arm,
                "hist_msgs": len(msgs), "hist_tokens_est": est_msgs(msgs),
                "sent_msgs": len(m2), "sent_tokens_est": est_msgs(m2),
                "folds": folds, "answer": ans, "gold": inst["answer"],
                "usage": u, "error": err,
            }
            rows.append(row)
            tag = "✅" if ans.strip() else "❌"
            print(f"  [{i}/{len(insts)}] {arm:<5} "
                  f"hist {row['hist_tokens_est']:>6} → sent {row['sent_tokens_est']:>6} "
                  f"(折 {folds:>3} 条)  {tag} {ans[:60]!r}")

    out = os.path.join(a.out, f"lm_{a.arm.replace(',', '_').replace('@', '')}_{int(time.time())}.json")
    json.dump(rows, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    ok = sum(1 for r in rows if r["answer"].strip())
    print()
    print(f"  完成 {len(rows)} 条 · 有答案 {ok} · 耗时 {time.time()-t0:.0f}s")
    print(f"  → {out}")
    # 管道判据
    import collections as _c
    by = _c.defaultdict(list)
    for r in rows:
        by[r["arm"]].append(r)
    print("  ── 按臂 ──")
    for arm, rs in by.items():
        answered = sum(1 for r in rs if r["answer"].strip())
        shrunk = sum(1 for r in rs if r["sent_tokens_est"] < r["hist_tokens_est"])
        tok = sum(r["sent_tokens_est"] for r in rs)
        print(f"    {arm:<10} 有答案 {answered}/{len(rs)} · 压缩生效 {shrunk}/{len(rs)} · 发送 {tok:,} tok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
