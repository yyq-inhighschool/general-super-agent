#!/usr/bin/env python3
"""额度闸门 —— 跑真 API 前先过这道，防再把免费额度跑超。

起因：2026-01-01 把阿里百炼 glm-5.4 的 100 万免费额度跑到 1,125,922（113%），
超出部分无支付方式 → 账号判欠费 → 全部模型锁死。用户明确要求「阿里别再用超了」。

用法：
    python3 quota_guard.py --model glm-5.4 --turns 200
    python3 quota_guard.py --model glm-5.4 --turns 200 --limit 1000000   # 显式额度
    python3 quota_guard.py --model mimo-v2.6-flash --turns 200 --credits-per-token 0.5
    python3 quota_guard.py --model mimo-v2.6-flash --used-credits 2720000000 --credits-per-token 0.5
    python3 quota_guard.py --report                                      # 只看台账

退出码：0 = 放行；1 = 拒绝（预计会超 **或 额度未知 / 单位不可比**）；2 = 参数/数据错误

估算口径：实测 200 轮 ≈ 54万~75万 tokens → 取 4,000 tok/轮 的保守系数。
        宁可拒得早，也不要再欠费。

单位口径（2026-01-01 用户给的数）：
    月价 ¥40 / 月额度 4,000,000,000 **Credits** → 1 亿 Credits = ¥1。
    但台账 events.jsonl 里只有 **token**（prompt+completion），没有任何 Credits 读数。
    ⇒ 只有 unit=="tokens" 的额度能与台账直接相减；
      unit=="credits" 的额度必须由调用方显式给换算率（--credits-per-token）或
      控制台读数（--used-credits），否则**拒绝**。
      绝不拿 token 直接除 Credits —— 那会印出一个量纲错的百分比
      （曾经的「已用 22,204,851 / 40 亿 = 1%」就是这么来的，已作废）。
    ¥ 只出现在本注脚做换算，不进任何判定逻辑。
"""
import argparse, glob, json, os, sys, collections

RUNS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs")
# 实测系数：200 轮 539K~753K → 2,700~3,770 tok/轮，取上限加余量
TOK_PER_TURN = 4000
# 已知额度（/模型）：limit + unit（"tokens" | "credits"）；没有的 = 未知（拒绝）
FREE_QUOTA = {
    # 用户 2026-01-01 给的**真实**月额度：40 亿 **Credits**（不是交接记录里那个 492 亿年付）
    # 当时状态：已用 68%（≈27.2 亿），剩 ≈12.8 亿
    # ⚠ 单位是 Credits，台账是 token，**两者不可直接相减**（见模块 docstring）
    "mimo-v2.6-flash": {"limit": 4_000_000_000, "unit": "credits"},
    "glm-5.4": {"limit": 1_000_000, "unit": "tokens"},
    "qwen-flash-2025-07-28": {"limit": 1_000_000, "unit": "tokens"},
    "qwen-mt-flash": {"limit": 1_000_000, "unit": "tokens"},
}


def ledger():
    """扫 runs/ 累计每个模型的 token。返回 {model: tokens}"""
    used = collections.defaultdict(int)
    for d in sorted(glob.glob(os.path.join(RUNS, "*", ""))):
        p = os.path.join(d, "events.jsonl")
        if not os.path.exists(p):
            continue
        model, tot = None, 0
        for line in open(p, encoding="utf-8"):
            try:
                e = json.loads(line)
            except Exception:
                continue
            u = e.get("api_usage")
            if not u:
                continue
            if e.get("model"):
                model = e["model"]
            tot += (u.get("prompt_tokens") or 0) + (u.get("completion_tokens") or 0)
        if model and tot:
            used[model] += tot
    return used


def _report_tag(q, t):
    """台账行尾的额度标签。单位不同不印百分比。"""
    if not q:
        return ""
    if q["unit"] == "tokens":
        pct = t / q["limit"] * 100
        return f"  额度 {q['limit']:,} tokens · 已用 {t:,} ({pct:.0f}%){'  ❌ 超了' if t >= q['limit'] else ''}"
    return (f"  额度 {q['limit']:,} Credits · 台账 {t:,} tokens"
            f"（**单位不同，不换算**；需 --credits-per-token 才能比）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--turns", type=int, default=200)
    ap.add_argument("--limit", type=int, help="显式额度，覆盖内置表")
    ap.add_argument("--limit-unit", choices=["tokens", "credits"], default="tokens",
                    help="--limit 的单位（默认 tokens）")
    ap.add_argument("--credits-per-token", type=float, default=None,
                    help="1 token 折多少 Credits（Credits 额度必填；由调用方标定，本文件不预设）")
    ap.add_argument("--used-credits", type=int, default=None,
                    help="控制台已读到的已用 Credits（只增不减，与换算值取大）")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()

    used = ledger()
    print("  ══ 额度台账 ══")
    for m, t in sorted(used.items(), key=lambda x: -x[1]):
        print(f"    {m:<34} {t:>10,} tokens{_report_tag(FREE_QUOTA.get(m), t)}")

    if a.report or not a.model:
        return 0

    if a.limit is not None:
        spec = {"limit": a.limit, "unit": a.limit_unit}
    else:
        spec = FREE_QUOTA.get(a.model)
    already = used.get(a.model, 0)
    plan = a.turns * TOK_PER_TURN

    print()
    print(f"  ══ 闸门：{a.model} ══")
    if spec is None:
        # 2026-01-01 第二次欠费的教训：阿里「超了就锁全号」，
        # 而 deepseek-v4.1-flash 根本没有 100 万免费额度，846K 就把 ¥1 烧穿了。
        # **对会锁号的供应商，未知额度必须默认拒绝**，除非调用方显式给 --limit。
        print(f"    已用 {already:,} tokens  +  本次预计 {plan:,} ({a.turns} 轮 × {TOK_PER_TURN})")
        print(f"    ❌ 拒绝：额度未知（不在内置表里），且该供应商超额会锁全号")
        print(f"       先去控制台查清剩余额度，再用 --limit <数字> [--limit-unit tokens|credits] 显式放行")
        return 1

    if spec["unit"] == "tokens":
        lim = spec["limit"]
        print(f"    已用 {already:,}  +  本次预计 {plan:,} ({a.turns} 轮 × {TOK_PER_TURN})  =  {already+plan:,}")
        print(f"    额度 {lim:,} tokens  →  剩余 {lim-already:,}")
        if already >= lim:
            print(f"    ❌ 拒绝：已用尽（{already:,} ≥ {lim:,}）")
            return 1
        if already + plan > lim:
            print(f"    ❌ 拒绝：预计 {already+plan:,} > {lim:,}（会超 {already+plan-lim:,}）")
            print(f"       降轮数到 {(lim-already)//TOK_PER_TURN} 轮以内，或换模型")
            return 1
        print(f"    ✅ 放行（还剩 {lim-already-plan:,} 余量）")
        return 0

    # ---- unit == "credits"：台账只有 token，必须先有显式换算率 ----
    rate = a.credits_per_token
    lim = spec["limit"]
    print(f"    额度 {lim:,} Credits · 台账 {already:,} tokens · 预计 {plan:,} tokens")
    if rate is None:
        print(f"    ❌ 拒绝：额度以 Credits 计，台账只数 token，单位不同不能相除")
        print(f"       二选一：--credits-per-token <1 token 折多少 Credits>"
              f"（可再加 --used-credits <控制台已用读数>）")
        print(f"       或改用控制台百分比自行判断后 --limit <数> --limit-unit tokens 显式放行")
        return 1
    used_c = int(already * rate)
    if a.used_credits is not None:
        used_c = max(used_c, a.used_credits)
    plan_c = int(plan * rate)
    print(f"    （换算率由调用方给：1 token = {rate:g} Credits · 未标定）")
    print(f"    折合已用 {used_c:,} Credits + 本次预计 {plan_c:,} = {used_c+plan_c:,}")
    if used_c >= lim:
        print(f"    ❌ 拒绝：已用尽（{used_c:,} ≥ {lim:,}）")
        return 1
    if used_c + plan_c > lim:
        print(f"    ❌ 拒绝：预计 {used_c+plan_c:,} > {lim:,}（会超 {used_c+plan_c-lim:,}）")
        print(f"       降轮数到 {(lim-used_c)//max(1,int(TOK_PER_TURN*rate))} 轮以内，或换模型")
        return 1
    print(f"    ✅ 放行（还剩 {lim-used_c-plan_c:,} Credits）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
