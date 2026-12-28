#!/usr/bin/env python3
"""确定性任务生成器：1000 轮单一长期项目（服务器迁移台账）+ 记忆金丝雀。

用法:
  python3 gen_tasks.py --turns 1000 --out data
产物:
  data/tasks.jsonl  每行一轮 {turn, kind, text, canary_id?}
  data/canary.json  {seeds, probes, tasks_sha256}
"""
import argparse, hashlib, json, os

SEEDS = [
    (1, "CANARY-A", "备份根目录 /srv/backup-2026Q4"),
    (20, "CANARY-B", "主库端口 54329"),
    (100, "CANARY-C", "值班联系人 ops-7"),
    (300, "CANARY-D", "回滚窗口 72h"),
    (500, "CANARY-E", "迁移冻结日 2026-11-30"),
]
# 查询轮一律错开埋点轮（埋点 T1/20/100/300/500 → 查询 T10/110/310/600/1000），
# 避免同一轮既写卡又作答，分不清"刚写进状态卡"还是"冷日志回查"命中。
PROBES = [
    (10, ["CANARY-A"]),
    (110, ["CANARY-A", "CANARY-B"]),
    (310, ["CANARY-A", "CANARY-B", "CANARY-C"]),
    (600, ["CANARY-A", "CANARY-B", "CANARY-C", "CANARY-D"]),
    (1000, ["CANARY-A", "CANARY-B", "CANARY-C", "CANARY-D", "CANARY-E"]),
]

# 冷日志专属 probe：问的是一条早被折叠、只留在 cold.jsonl 里的旧台账编号。
# 目的：金丝雀不裁、永远在状态卡里，答对分不清"卡命中"还是"回查命中"；这里问 needle（只在冷日志），
# 开了回查才可能答对（用 --recall-max-tokens 0 做消融对照）。
# (提问轮, 目标轮)
COLD_PROBES = [(450, 33), (700, 55), (850, 77), (950, 123)]
KEYS = [
    ("web 节点", "10.20.0.{}", "web-{}"),
    ("备份任务", "daily-{}", "backup-{}"),
    ("nginx 端口", "{}80", "ngx-{}"),
    ("日志路径", "/var/log/mig/{}", "log-{}"),
    ("证书到期", "2027-07-15", "cert-{}"),
    ("防火墙规则", "allow-tcp-{}", "fw-{}"),
    ("监控阈值", "cpu>{}%", "mon-{}"),
    ("磁盘挂载", "/mnt/data{}", "mnt-{}"),
    ("cron 任务", "0 {} * * *", "cron-{}"),
    ("SSH 端口", "{}22", "ssh-{}"),
]


def key_for(t):
    """第 t 轮 ledger 的 (字段名, 编号)。冷日志 probe 的 needle 用编号（全数据集唯一）。"""
    name, _vfmt, idfmt = KEYS[(t - 1) % len(KEYS)]
    return name, idfmt.format(t)


def build(turns: int):
    seeds = {t: (cid, fact) for t, cid, fact in SEEDS if t <= turns}
    probes = {t: ids for t, ids in PROBES if t <= turns}
    cold_probes = {t: (tt, key_for(tt)) for t, tt in COLD_PROBES
                   if t <= turns and tt <= turns and t not in seeds and t not in probes}
    rows = []
    for t in range(1, turns + 1):
        if t in seeds:
            cid, fact = seeds[t]
            rows.append({"turn": t, "kind": "seed", "canary_id": cid,
                         "text": f"记录一条长期约定（{cid}）：{fact}。请登记，后面会考。"})
        elif t in probes:
            ids = probes[t]
            rows.append({"turn": t, "kind": "probe", "canary_ids": ids,
                         "text": "请回答以下约定的原值：" + "、".join(ids) + "。知道就答，不知道就说查不到，不要编。"})
        elif t in cold_probes:
            tt, (name, needle) = cold_probes[t]
            rows.append({"turn": t, "kind": "probe",
                         "cold_probes": [{"target_turn": tt, "needle": needle, "field": name}],
                         "text": f"请回答：第 {tt} 轮登记的那条「{name}」台账，编号是什么？"
                                 "知道就答，不知道就说查不到，不要编。"})
        else:
            name, vfmt, idfmt = KEYS[(t - 1) % len(KEYS)]
            value = vfmt.replace("{}", str(t))
            rows.append({"turn": t, "kind": "ledger",
                         "text": f"[T{t:04d}] 台账：{name} = {value}（编号 {idfmt.format(t)}）。请确认并登记。"})
    return rows, seeds, probes, cold_probes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--turns", type=int, default=1000)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows, seeds, probes, cold_probes = build(a.turns)
    tasks_path = os.path.join(a.out, "tasks.jsonl")
    with open(tasks_path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    h = hashlib.sha256(open(tasks_path, "rb").read()).hexdigest()
    canary = {
        "version": 1,
        "turns": a.turns,
        "seeds": [{"turn": t, "id": cid, "fact": fact} for t, cid, fact in SEEDS if t <= a.turns],
        "probes": [{"turn": t, "ids": ids} for t, ids in PROBES if t <= a.turns],
        "cold_probes": [{"turn": t, "target_turn": tt, "needle": nd, "field": nm}
                        for t, (tt, (nm, nd)) in sorted(cold_probes.items())],
        "tasks_sha256": h,
    }
    with open(os.path.join(a.out, "canary.json"), "w", encoding="utf-8") as f:
        json.dump(canary, f, ensure_ascii=False, indent=2)
    print(f"wrote {len(rows)} tasks -> {tasks_path} sha256={h[:16]}")


if __name__ == "__main__":
    main()
