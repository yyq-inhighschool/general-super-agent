#!/usr/bin/env python3
"""额度闸门 —— 跑真 API 前先过这道，防再把免费额度跑超。

起因：2026-01-01 把阿里百炼 glm-5.4 的 100 万免费额度跑到 1,125,922（113%），
超出部分无支付方式 → 账号判欠费 → 全部模型锁死。用户明确要求「阿里别再用超了」。

用法：
    python3 quota_guard.py --model glm-5.4 --turns 200
    python3 quota_guard.py --model glm-5.4 --turns 200 --limit 1000000   # 显式额度
    python3 quota_guard.py --report                                      # 只看台账

退出码：0 = 放行；1 = 拒绝（预计会超 **或 额度未知**）；2 = 参数/数据错误

估算口径：实测 200 轮 ≈ 54万~75万 tokens → 取 4,000 tok/轮 的保守系数。
        宁可拒得早，也不要再欠费。
"""
import argparse, glob, json, os, sys, collections

RUNS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs")
# 实测系数：200 轮 539K~753K → 2,700~3,770 tok/轮，取上限加余量
# 单位口径（2026-01-01 用户给的数，外部核审要求两套单位不混算）：
#   月价 ¥40 / 月额度 4,000,000,000 Credits  →  **1 亿 Credits = ¥1**
#   本文件**只认 Credits**（控制台只给 Credits / 百分比时最可靠）。
#   ¥ 只出现在本注脚做换算，不进任何判定逻辑。
CNY_PER_100M_CREDITS = 1.0     # 1 亿 Credits = ¥1
TOK_PER_TURN = 4000
# 已知免费额度（/模型）；没有的用 None 表示"未知，不拦"
FREE_QUOTA = {
    # 用户 2026-01-01 给的**真实**月额度：40 亿 Credits（不是交接记录里那个 492 亿年付）
    # 当时状态：已用 68%（≈27.2 亿），剩 ≈12.8 亿
    # 本表按月总量 40 亿设上限；「已用 68%」是控制台读数，不在此表里累计，
    # 所以这里只防「单次/累计 run 把整月跑飞」，不等于真实余额。
    "mimo-v2.6-flash": 4_000_000_000,
    "glm-5.4": 1_000_000,
    "qwen-flash-2025-07-28": 1_000_000,
    "qwen-mt-flash": 1_000_000,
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--turns", type=int, default=200)
    ap.add_argument("--limit", type=int, help="显式额度，覆盖内置表")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()

    used = ledger()
    print("  ══ 额度台账 ══")
    for m, t in sorted(used.items(), key=lambda x: -x[1]):
        q = FREE_QUOTA.get(m)
        tag = f"  额度 {q:,} 已用 {t:,} ({t/q*100:.0f}%){'  ❌ 超了' if q and t >= q else ''}" if q else ""
        print(f"    {m:<34} {t:>10,}{tag}")

    if a.report or not a.model:
        return 0

    lim = a.limit if a.limit is not None else FREE_QUOTA.get(a.model)
    already = used.get(a.model, 0)
    plan = a.turns * TOK_PER_TURN
    print()
    print(f"  ══ 闸门：{a.model} ══")
    print(f"    已用 {already:,}  +  本次预计 {plan:,} ({a.turns} 轮 × {TOK_PER_TURN})  =  {already+plan:,}")
    if lim is None:
        # 2026-01-01 第二次欠费的教训：阿里「超了就锁全号」，
        # 而 deepseek-v4.1-flash 根本没有 100 万免费额度，846K 就把 ¥1 烧穿了。
        # **对会锁号的供应商，未知额度必须默认拒绝**，除非调用方显式给 --limit。
        print(f"    ❌ 拒绝：额度未知（不在内置表里），且该供应商超额会锁全号")
        print(f"       先去控制台查清剩余额度，再用 --limit <数字> 显式放行")
        return 1
    print(f"    额度 {lim:,}  →  剩余 {lim-already:,}")
    if already >= lim:
        print(f"    ❌ 拒绝：已用尽（{already:,} ≥ {lim:,}）")
        return 1
    if already + plan > lim:
        print(f"    ❌ 拒绝：预计 {already+plan:,} > {lim:,}（会超 {already+plan-lim:,}）")
        print(f"       降轮数到 {(lim-already)//TOK_PER_TURN} 轮以内，或换模型")
        return 1
    print(f"    ✅ 放行（还剩 {lim-already-plan:,} 余量）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
