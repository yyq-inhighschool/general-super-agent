# HANDOFF：real50 执行单（交给有 key 的 agent）

> 你拿到的是 GSA（General Super Agent）上下文工程实验的最小可跑包。
> 本单只做一件事：**跑 50 轮真实 API，证明五列指标站得住**。不要扩功能、不要扩轮次。

## 0. 一句话背景

GSA 不自己写压缩算法，只做「单会话永续外壳」：固定 system（A）+ 只追加的 history（B）+ 尾部用户消息（D 当前输入 + C 状态卡/回查片段）。
`experiments/harness.py` 已带经济学门禁、真实 usage 对账、冷日志回查、状态卡锚定、单写锁与崩溃恢复。
现有 mock 结果（全是 simulated）只证明管道能跑，**不构成真实证据**。你这次的任务就是补真实证据。

## 1. 目录与自检（先做，30 秒）

```bash
unzip 上下文工程.zip -d gsa && cd gsa/gsa-fix/experiments
python3 tests_p0.py        # 期望：ALL 52 CHECKS PASSED
python3 tests_cli.py       # 期望：6/6 通过
sha256sum harness.py | cut -c1-16   # 期望：dc829e568782efa4，不一致就别跑，先问
```

如果数值对不上：**停下来**，不要修改任何代码，把输出贴回。

## 2. 环境变量

任选其一供应商（都是 OpenAI 兼容协议）：

**A. 小米 MiMo（推荐，映射已内置）**
```bash
export OPENAI_API_KEY=sk-xxx          # MiMo 控制台按量计费 key（小米账号登录 mimo.mi.com）
export OPENAI_BASE_URL=https://api.xiaomimimo.com/v1
export OPENAI_MODEL=mimo-v2.6-flash   # 便宜；也可试 mimo-v2.6-pro
export GSA_PROVIDER=mimo
```

**B. 其他 OpenAI 兼容端点（DeepSeek / 硅基流动 / 阿里百炼 / 智谱 / OpenRouter）**
```bash
export OPENAI_API_KEY=...
export OPENAI_BASE_URL=https://api.deepseek.com/v1
export OPENAI_MODEL=deepseek-chat
export GSA_PROVIDER=openai
```

- 不要用 `--provider mock` 冒充真实结果。
- 全程固定 provider / 模型 / 价目，中途不换（不换模型、不改温度、不改 base）。

## 3. 跑 real50

```bash
python3 cli.py run --tasks data/tasks.jsonl --turns 50 --cap 8000 \
  --out runs/real50 --provider "$GSA_PROVIDER" \
  --budget-tokens 300000 --degrade stop
python3 cli.py status --run runs/real50
python3 cli.py verify --run runs/real50      # 期望 9/9；有一次 FAIL 就停下来
```

- `--degrade stop`：宁可停下也不自动改参数（第一轮真跑用这个）。
- `--budget-tokens 300000`：成功响应 usage 的硬帽，**不是财务上限**（失败重试不计入，见第 5 节）。
- 成本参考：MiMo `mimo-v2.6-flash` 输入未命中 ¥1.00/M、命中 ¥0.02/M、输出 ¥2.00/M；50 轮几十万 token，预计几毛钱。

## 4. 验收只看着五列（最关键，别加戏）

```python
import json
evs=[json.loads(l) for l in open('runs/real50/events.jsonl',encoding='utf-8')]
real=[e for e in evs if e.get('usage_source')=='api_usage']
print('turns',len(evs),'api_usage',len(real))
print('sent>limit:',[e['turn'] for e in evs if e['sent_tokens']>e['limit']])
print('real_over_cap:',[e['turn'] for e in real if e.get('cap_exceeded_by_real_usage')])
print('cached_missing:',[e['turn'] for e in real if e.get('cached_tokens') in (None,'MISSING')])
print('cached_field:',{e.get('cached_field') for e in real})
print('rebuild_turns:',[e['turn'] for e in evs if e.get('ab_continuity')=='rebuild'])
print('fold_turns:',[e['turn'] for e in evs if e.get('folds')])
print('failed_attempts:',sum(e.get('failed_attempts',0) for e in evs))
```

| # | 列 | 通过标准 |
|---|---|---|
| 1 | `sent_tokens ≤ limit` 且与 `api_prompt_tokens` 对账 | 无一行 `sent > limit`；`deviation_pct` 有值 |
| 2 | `deviation_pct` 分布 | 打印中位数/最大值；**T1–T10 标定前单独看**，T11+ 另算（见下） |
| 3 | `cached_tokens` | 非 MISSING（0 也算值），记 `cached_field`（MiMo 应为 `prompt_tokens_details.cached_tokens`） |
| 4 | `cap_exceeded_by_real_usage` | 为 0；若有非零，**如实报轮次**，不算通过 |
| 5 | `rebuild` 只在压缩轮 | `rebuild_turns` 必须是 `fold_turns` 的子集 |

标定窗口拆分（非常重要，勿混）：

```python
import json, statistics as st
evs=[json.loads(l) for l in open('runs/real50/events.jsonl',encoding='utf-8')]
evs=[e for e in evs if e.get('usage_source')=='api_usage']
for name,sub in [('T1-T10 标定前',[e for e in evs if (e.get('calib_samples') or 0) <= 10]),
                 ('T11+ 标定后',[e for e in evs if (e.get('calib_samples') or 0) > 10])]:
    d=[e['deviation_pct'] for e in sub if e.get('deviation_pct') is not None]
    print(name,'n=',len(sub),'median=',st.median(d) if d else None,'max=',max(d) if d else None,
          'real_over=',sum(1 for e in sub if e.get('cap_exceeded_by_real_usage')))
```

注意：事件里的 `calib_samples` 是**响应后**的样本数，所以 T1–T10 的请求按 1.0 放行，归入「<=10」组。

**预期**：`--cap 8000` 跑 50 轮大概率**不触发压缩**（mock 里最大 sent 才 2782）。那么 `fold_turns` 为空、`rebuild_turns` 为空、cold 日志为空、`recall.injected` 为空。
这是正常，**报告只能写「未触发压缩，回查未验证」，不能写成回查成功或失败**；五列里第 5 列也只能写「无压缩轮，N/A」。
若确实触发了压缩，再按下面的规则判真回查。

## 5. 三条口径（写报告时必须遵守）

1. **回查真假分开**：只有同时满足 `recall.injected` 非空、`pointer` 以 `cold://` 开头、`probe.in_state_card == false`、`in_recent_b == false`、`in_answer == true`，才叫「冷日志回查命中」；`in_state_card == true` 答对只算「状态卡命中」。当前任务集的金丝雀不裁、永远在卡里，分不清两者；真正的冷日志 probe 在 T450/700/850/950，但如果 50 轮不压缩就轮不到它们。
2. **失败请求不算进预算**：`--budget-tokens` 只累计成功响应的 usage。报告要保留「失败/重试请求 N 次（未纳入预算）」，如供应商对失败也计费，需另行说明。
3. **模拟与真实分开**：事件里 `usage_source` 只会是 `simulated` 或 `api_usage`；报告中不得把 `simulated` 数字写成实测。

## 6. 跑完要回报的内容（缺一不可）

- `runs/real50/report.md` 全文；
- 上面第 4 节两段脚本的完整输出；
- `events.jsonl` 里首个事件与 T10、T25、T50 三行（`head -1`、`sed -n '10p;25p;50p'`）；
- 若发生压缩：`fold_turns`、每次的 `fold_trigger`、`recall.injected` 与 probe 结果；
- 任何非 200 响应/报错原文（不要静默重试超过 harness 自带的 2 次）。

**不要做的**：不改 `harness.py`；不把 `--provider mock` 结果插进 real 目录；不扩到 200/1000；不把 `pytest`/单测当实测；发现指标不过就停了贴回来，别现场调参。

## 7. 常见故障对照

| 现象 | 先查 |
|---|---|
| 401 / 403 | key 是否 `sk-` 开头、是否贴了多余空格、base 是否 `/v1` 结尾 |
| 400 参数错 | 若是非 MiMo 的 openai 端点报 `max_completion_tokens`/`thinking` 错，确认用的是 `--provider openai` 而不是 `mimo` |
| `cached_tokens` 全 MISSING | 看 `usage_keys` 字段里返回了哪些 key；把原始 usage JSON 贴回来，需要加字段映射 |
| `deviation_pct` 偏大（>20%） | 看是否仍在 T1–T10（正常），或 `tokenizer=char` 误差；先别改，报回来 |
| 某轮 `sent > limit` 或 `real_over` 非零 | 立刻停，贴该轮事件整行；这是真问题 |
| 中途中断 | 直接同命令重跑（锁会自动清、未提交行会丢弃并写 `recovery.jsonl`），不要手工改 `state.json` |

## 8. 当前状态一览

- harness 版本 v1.2.1，hash `dc829e568782efa4`（以 `sha256sum` 为准）；
- 确定性单测 52 条 + CLI 单测 6 条全过；`cli verify` 9 条；
- 5 个 mock 矩阵（simulated）：smoke10 / tight500 / t50 / t1000 / strict350；
  t1000：1000 轮、折叠 1998 条、288 次压缩事件、extend 711 / rebuild 287、`sent>limit` 0、`real_over` 0；
- 数据：`data/tasks.jsonl` 生成，`tasks_sha256 a4fb063e39af5197`；
- 未验证：真实 API 的 `cached_tokens`、`deviation_pct`、失败请求成本、真实回查收益（只在有压缩时才可验）；
- 已知边界（不阻塞 real50）：probe 作答未自动评分；mock 不模拟缓存；工具尾 R 未实现；单写锁不做乐观版本号。
