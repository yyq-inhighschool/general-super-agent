#!/bin/bash
# gsa_fork 离线单测 —— 两组，全部零会话 / 零模型 / 零网络 / 零 token
#   ① fork.test.mjs     DSH 纯函数语义基线（正例 + mid-turn 反例）
#   ② gsaFork.test.mjs  工具本体（映射 / 三道硬校验 / 迁移拒绝 / Remote 打桩）
set -e
cd "$(dirname "$0")"
echo "═══ ① DSH 语义基线 ═══"
node setup.mjs >/dev/null
node --import /tmp/gsafork/ts.mjs /tmp/gsafork/fork.test.mjs
echo
echo "═══ ② gsa_fork 工具本体 ═══"
node gsaFork.test.mjs
