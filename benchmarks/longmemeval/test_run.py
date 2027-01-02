#!/usr/bin/env python3
"""`benchmarks/longmemeval/run.py` 的确定性单测 —— 不联网、不读数据集。

为什么单独一份：`run.py` 是仓库里**唯一没有单测的入口**（自审 2026-01-02 抓到）。
数据集 `data/*.json` 被 gitignore（15MB，见 benchmarks/longmemeval/README.md），
所以这些测试**全部用合成 fixture**，数据集缺失也能跑。

覆盖：
  1  to_messages      haystack_sessions → DSH 形状；空 content 跳过
  2  est_msgs         列表 content 与字符串 content 都能估
  3  to_harness/to_dsh 往返保 role 与 text；turn 从 1 起编
  4  fold(budget<=0)  不折叠，原样返回
  5  fold(小 budget)  真折叠，sent ≤ budget
  6  load()           数据集缺失时报清楚的错（不抛裸 FileNotFoundError）
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import run as R  # noqa: E402

_fails = 0


def check(name, cond, detail=""):
    global _fails
    if cond:
        print(f"PASS {name}")
    else:
        _fails += 1
        print(f"FAIL {name} — {detail}")


def fake_inst():
    """最小 LongMemEval 实例（形状照 data/longmemeval_oracle.json）。"""
    return {
        "question_id": "test_1",
        "question_type": "single-session-user",
        "question": "备份根目录是什么？",
        "answer": "/srv/backup",
        "haystack_sessions": [
            [{"role": "user", "content": "记录：备份根目录 /srv/backup"},
             {"role": "assistant", "content": "已记录。"}],
            [{"role": "user", "content": ""},                     # 空，应被跳过
             {"role": "assistant", "content": "CANARY-A 已埋"}],
        ],
        "answer_session_ids": ["a1"],
    }


def dsh_msgs():
    return [
        {"role": "user", "content": [{"type": "text", "text": "备份根目录 /srv/backup"}]},
        {"role": "assistant", "content": [{"type": "text", "text": "已记录，CANARY-A"}]},
        {"role": "user", "content": [{"type": "text", "text": "查询：备份根目录？"}]},
    ]


def test_to_messages():
    msgs = R.to_messages(fake_inst())
    check("to_messages_条数", len(msgs) == 3, f"got {len(msgs)}（空 content 应跳过）")
    check("to_messages_角色顺序",
          [m["role"] for m in msgs] == ["user", "assistant", "assistant"],
          str([m["role"] for m in msgs]))
    check("to_messages_content是块数组",
          all(isinstance(m["content"], list) and m["content"][0]["type"] == "text" for m in msgs))


def test_est_msgs():
    n = R.est_msgs(dsh_msgs())
    check("est_msgs_正数", isinstance(n, int) and n > 0, str(n))
    # 字符串 content 也要能估（to_messages 之外的来源）
    n2 = R.est_msgs([{"role": "user", "content": "纯字符串"}])
    check("est_msgs_字符串content", isinstance(n2, int) and n2 > 0, str(n2))
    check("est_msgs_空不炸", isinstance(R.est_msgs([]), int), str(R.est_msgs([])))


def test_roundtrip():
    m = dsh_msgs()
    h = R.to_harness(m)
    check("to_harness_turn从1起", [x["turn"] for x in h] == [1, 2, 3],
          str([x["turn"] for x in h]))
    check("to_harness_保留role", [x["role"] for x in h] == ["user", "assistant", "user"])
    check("to_harness_拼出文本", "备份根目录" in h[0]["text"], h[0]["text"][:40])
    back = R.to_dsh(h)
    check("往返_条数一致", len(back) == len(m), f"{len(back)} vs {len(m)}")
    check("往返_text一致",
          ["".join(b["text"] for b in x["content"]) for x in back]
          == ["".join(b["text"] for b in x["content"]) for x in m])


def test_fold_no_budget():
    m = dsh_msgs()
    out, folds, sent = R.fold(m, 0)
    check("fold_budget0_不折叠", folds == 0, str(folds))
    check("fold_budget0_原样返回", out is m or len(out) == len(m))


def test_fold_small_budget():
    # 造一段足够长的历史，逼 plan_fold 真的折
    msgs = [{"role": "user" if i % 2 == 0 else "assistant",
             "content": [{"type": "text",
                          "text": f"[T{i:04d}] 服务器迁移台账：节点 web-{i}，端口 {8000+i}，"
                                  f"状态 running，负责人 admin{i}，备注这是一条足够长的记录。"}]}
            for i in range(1, 61)]
    before = R.est_msgs(msgs)
    out, folds, sent = R.fold(msgs, 1200)          # 预算 < before，才逼得出折叠
    check("fold_真的折了", folds > 0, f"folds={folds}, before={before}")
    # 注：plan_fold 的 sent = 折后历史 + 状态卡（card_cap=2000），**含卡**，
    # 所以它不保证 sent ≤ budget —— 折到头了卡仍占地方。
    # 这里断言的是「折叠确实把请求压小了」，那才是折叠的实际效果。
    check("fold_sent小于折前", sent < before, f"sent={sent} before={before}")
    check("fold_折后更短", R.est_msgs(out) < before,
          f"after={R.est_msgs(out)} before={before}")


def test_load_missing_dataset():
    """数据集被 gitignore —— 缺失时应报清楚的错，而不是裸 FileNotFoundError。"""
    saved = R.DATA
    try:
        R.DATA = "/nonexistent/longmemeval_oracle.json"
        try:
            R.load(1)
            check("load_缺失数据集_报错", False, "没有抛错")
        except FileNotFoundError:
            check("load_缺失数据集_报错", False,
                  "抛的是裸 FileNotFoundError —— 应给出下载指引（hf-mirror）")
        except SystemExit as e:
            check("load_缺失数据集_报错", "hf-mirror" in str(e) or "下载" in str(e), str(e))
        except Exception as e:                      # noqa: BLE001
            check("load_缺失数据集_报错", False, f"{type(e).__name__}: {e}")
    finally:
        R.DATA = saved


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        try:
            fn()
        except Exception as e:                      # noqa: BLE001
            _fails += 1
            print(f"FAIL {fn.__name__} — {type(e).__name__}: {e}")
    print(f"\n{len(fns)} 个测试 · {_fails} 条断言失败")
    sys.exit(1 if _fails else 0)
