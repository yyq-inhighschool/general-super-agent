#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B0 / B1 基线对照 —— 预注册 docs/REAL50_PREREG.md §2 的两条基线。

**为什么要独立脚本**：B0/B1 的意义就是"不走 GSA 那套治理"，塞进 harness.py 只会
把被测对象和对照组搅在一起，还会动 harness_sha。所以这里只复用 harness 的
SYSTEM / canonical_tools / build_messages，保证**三组只差被测变量**。

  B1 稳定前缀全量  固定前缀 + append-only 历史，不裁剪   → 命中率上限参照
  B0 朴素基线      每轮把动态时间/轮次塞进 System        → 展示"前缀不稳"的代价

同模型、同价目表、同任务、同参数（与 runs/real50 对齐）。
用法:
  OPENAI_API_KEY=... OPENAI_BASE_URL=... OPENAI_MODEL=... \
  python3 baselines.py --arm b0 --turns 50 --out runs/baseline_b0
"""
import argparse, json, os, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H


def post_chat(system_prompt, history, user_tail, model, base, key, max_tokens=256):
    msgs = [{"role": "system", "content": system_prompt}]
    msgs += [{"role": m["role"], "content": m["text"]} for m in history]
    msgs.append({"role": "user", "content": user_tail})
    body = json.dumps({
        "model": model, "messages": msgs,
        "max_tokens": max_tokens, "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions", data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["b0", "b1"], required=True)
    ap.add_argument("--turns", type=int, default=50)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tasks", default="data/tasks.jsonl")
    a = ap.parse_args()

    key = os.environ["OPENAI_API_KEY"]
    base = os.environ["OPENAI_BASE_URL"]
    model = os.environ.get("OPENAI_MODEL", "mimo-v2.6-flash")

    prefix, _ph = H.build_prefix()          # A = SYSTEM + canonical_tools，与 GSA 同源
    tasks = [json.loads(l) for l in open(a.tasks, encoding="utf-8")][: a.turns]

    os.makedirs(a.out, exist_ok=True)
    ev_path = os.path.join(a.out, "events.jsonl")
    rows, history = [], []

    with open(ev_path, "w", encoding="utf-8") as f:
        for i, t in enumerate(tasks, 1):
            # 唯一被测变量在这里：
            #   B1 → 前缀恒定
            #   B0 → 每轮往 System 里塞轮次与时间，前缀必变
            if a.arm == "b0":
                sys_p = prefix + f"\n[turn={i}; time={time.strftime('%Y-%m-%dT%H:%M:%S%z')}]"
            else:
                sys_p = prefix

            resp = post_chat(sys_p, history, t["text"], model, base, key)
            u = resp.get("usage", {}) or {}
            det = u.get("prompt_tokens_details") or {}
            row = {
                "turn": i, "arm": a.arm, "provider": "openai", "model": model,
                "system_len": len(sys_p),
                "prefix_changed": (i > 1 and sys_p != prev_sys) if a.arm == "b0" else False,
                "api_usage": {
                    "prompt_tokens": u.get("prompt_tokens"),
                    "completion_tokens": u.get("completion_tokens"),
                    "total_tokens": u.get("total_tokens"),
                    "cached_tokens": det.get("cached_tokens"),
                    "cached_field": "prompt_tokens_details.cached_tokens"
                                   if "cached_tokens" in det else None,
                },
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            prev_sys = sys_p
            # append-only：把这轮问答并进历史（B0/B1 都不裁剪）
            history.append({"role": "user", "text": t["text"]})
            msg = (resp.get("choices") or [{}])[0].get("message", {}) or {}
            history.append({"role": "assistant", "text": msg.get("content") or ""})
            print(f"  T{i:>2} prompt={row['api_usage']['prompt_tokens']:>5} "
                  f"cached={row['api_usage']['cached_tokens']} "
                  f"syslen={row['system_len']}", flush=True)

    P = sum(r["api_usage"]["prompt_tokens"] or 0 for r in rows)
    C = sum(r["api_usage"]["completion_tokens"] or 0 for r in rows)
    T = sum(r["api_usage"]["total_tokens"] or 0 for r in rows)
    CA = sum(r["api_usage"]["cached_tokens"] or 0 for r in rows)
    summ = {"arm": a.arm, "turns": len(rows), "model": model,
            "prompt_tokens": P, "completion_tokens": C, "total_tokens": T,
            "cached_tokens": CA,
            "cache_hit_pct": round(CA / P * 100, 2) if P else None,
            "prefix_changed_turns": sum(1 for r in rows if r.get("prefix_changed"))}
    json.dump(summ, open(os.path.join(a.out, "summary.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=2)
    print("\n" + json.dumps(summ, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
