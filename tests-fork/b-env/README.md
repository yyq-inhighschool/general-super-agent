# 检查点 1（②）的隔离环境 —— 状态：**部分验证**

## 结论口径（按止损线）

> **② 部分验证：`gsa_fork` 已到 controller，fork 成功未在同一次 run 验到。**
>
> 不是「fork 成了」——派发与 fork 成功**没有在同一次运行里同时出现**。

## 已验（有实测证据）

| 项 | 证据 |
|---|---|
| 隔离 `$DSH_HOME` 跑通 | 无真实凭据、不碰 3080、假 provider 只绑 `127.0.0.1:18099` |
| 假 provider 标准 OpenAI SSE | `stream=true` + `delta.tool_calls` + `[DONE]`；pi-ai 用官方 openai SDK 解析（`openai-completions.js:136/:380`） |
| 插件装上、agent loop 真跑 | 会话建立、`msgs` 递增、`turn/end` 闭合 |
| 两阶段设计成立 | 阶段1 `TURN1_DONE` → 阶段2 `--session-id` 采纳开 turn2 |
| **`gsa_fork` 被真派发过** | 两轮实测有 `tool/call {name:"gsa_fork"}` + `tool/result` |
| fork 已到 controller | 见下「已修的三处」的第 2 条对应报错 |

## 未验

- **fork 返回 `sessionId`、子会话进列表、payload 逐字节一致、mid-turn 自家拒绝** —— 四条判据**一条都没在真机上验到**
- 原因：`gsa_fork` 的派发**不稳定** —— 早期某轮派发了，之后所有轮（含对照组）均 0 派发

## 对照实验（按止损线做的那组 15 分钟对照）

```
A 组   含 preset-standard 最小注册（plugins: []）  → 0 派发
CTRL   仅删 preset-standard，其余完全相同          → 0 派发
⇒ preset-standard 不是唯一变量，定不下来 → 转 C 收口
```

## 顺带抓到的三个真 bug（**离线测不出来**，已修并提交）

| # | bug | 修法 |
|---|---|---|
| 1 | `ctx.tools` 裸读 → 真 Cordis 抛 `cannot get property "tools" without inject` | 改 `ctx.get("tools")`；**打桩 ctx 看不出来** |
| 2 | `ctx.remote` 同款 inject 错 | 改 `ctx.get("sessionController")`（`@Remote('fork')` 标注的就是它） |
| 3 | 失败分支漏 `sessionId` → `INVALID_TOOL_OUTPUT` | 所有失败返回补 `sessionId` |

**⇒ 又一次印证「离线全绿 ≠ 装得上」。**

## 环境要点（复现用）

- 依赖链：`session-controller → fileUploads → file-upload → connection`
- `session-controller` 由 `dsh-web-app` 提供，但**整包与 `dsh-headless` 冲突**（0 参数 vs 1 参数）→ 手动 `insert`
- `dsh-cmdline` **不是 bundle**（`declares no dsh.bundle`）
- headless 参数：`dsh --profile b --session-id <id> "<task>"`

## 文件

- `fake-provider.mjs` —— 两阶段（`/tmp/gsa-b/mode` = `text` / `fork`），标准 OpenAI SSE
- `twophase.sh` —— 阶段1 造闭合 turn → 阶段2 采纳开 turn2
- `profile-patch.yml` / `profile-package.json` —— 隔离 profile 的两份配置
