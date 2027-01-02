#!/bin/bash
# gsa_fork 离线单测 —— 零会话、零模型、零网络、零 token
set -e
cd "$(dirname "$0")"
node setup.mjs
node --import /tmp/gsafork/ts.mjs /tmp/gsafork/fork.test.mjs
