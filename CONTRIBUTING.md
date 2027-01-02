# 交接：接手 GSA 前先读这个

> **写于 2026-01-02（`aad7ccf`）。**
>
> 作者是高中生。**我已经付出了在我作为一个普通高中生所可接受范围内的投入。**
> 项目里还有许多需要大量时间、精力和金钱的部分，是我短时间内难以完成的。
> 同时我也陷入了「这个项目到底是否优秀、是否有用」的自我怀疑 ——
> **需要社区的反馈，才能获得把它坚持做完的动力。**
>
> 下面分两部分：**我已经完成了的**，以及**为了控制成本而不得不放弃的**。

## 0.1 我已经完成的

| 类别 | 内容 |
|---|---|
| **核心 harness** | `experiments/harness.py`：A 前缀冻结 / B 只追加 / C 尾部 + 经济学门禁 + 冷日志回查 + 断点续跑 + 预算轮前闸 |
| **CLI** | `run / status / verify / export / import` 五个命令，`verify` 13 条检查（lazy 14） |
| **测试** | **156 条 / 9 套件**（p0 74 · cli 8 · image 11 · image_set 8 · image_album 9 · image_table 12 · image_cats 10 · quota 13 · foldsum 11） |
| **分叉语义** | `tests-fork/` **21 + 30 条**（turn-end 正例 + mid-turn 反例 + 工具本体），纯函数零成本 |
| **DSH 插件** | `dsh-plugin/`：`gsaTransform` / `gsa_switch` / `gsa_fork`，**真机跑通**（`test.mjs 7/7` · `verify.mjs 6/6`） |
| **真实 API 证据** | 20+ run（MiMo / MiniMax / DashScope / OpenRouter），实算 `100/2/200` 价目 |
| **省钱结论** | lazy vs inline **省 73.2%**；vs B1 **省 66.7%**（MiMo）/ **50.9%**（MiniMax）；**CV 10.1% vs 52.9%** |
| **额度闸门** | `quota_guard.py` + 13 单测 —— 单位不混算、**额度未知一律拒绝**（两次欠费事故的教训） |
| **语义摘要** | `--fold-summarize` 钩子 + 批量调用 + 缓存 + 单测；**代码已完，只差花钱验收** |
| **后台蒸馏** | `--dream-every N`（提前备料）+ 单测 |
| **外部基准** | LongMemEval 500 题已下，**阶段①②已跑**（3 题冒烟 + 50×3 臂对照） |
| **文档** | 六语言 README（900+ 行 / 49 标题）+ `provenance/` 7 份留档 + 缺口清单 A–F 闭合 |

## 0.2 为了控制成本而不得不放弃的

| 放弃的 | 原计划成本 | 为什么放弃 |
|---|---|---|
| **LongMemEval 阶段③**（oracle 500） | ≈**¥8.7** | 钱 |
| **LongMemEval 阶段④**（标准 `s` 500，唯一能与 billion-context 横比的） | ≈**¥47** | 钱 |
| **黄金集回归**（每次跑） | ≈¥1.7/次 | 钱 —— 造题免了（用现成 500 题），但**跑要钱** |
| **OpenCode Go 订阅**（一份覆盖 ds/mimo/glm） | **$10/月** | 钱；且 `/v1/chat/completions` 是否真通**未核** |


## 0. 一句话状态

**Phase 0 完成**：harness + CLI + 156 条单测 + DSH 插件（真机跑通）+ 20+ 真实 API run；
**内核层（语义记忆 / 真 recall / TTL 对齐）未交付**；**`src/` 与 §9 未开始**。

**能自证的都自证了；需要花钱或需要真机的，标了 `未核`。**

---

## 1. 你接手后**能立刻做**的（按性价比排序）

| # | 项 | 估时 | 花钱？ | 卡在哪 |
|---|---|---|---|---|
| 1 | **黄金集回归** | **1–2 h** | 每次跑 ¥1.7 | `benchmarks/longmemeval/` 已就绪（500 题已下、`run.py` 能跑），**只差接一条命令 + 定分数门槛** |
| 2 | **语义记忆验收** | **半天** | ¥0.05–0.5 | **代码已写完**（`--fold-summarize` + 8 单测），**只差跑真 API 对照「摘要 vs 截 32 字」的准确率** |
| 3 | **TTL 对齐** | 2–3 h | ¥0.01 | 逻辑几行，**但各家长 TTL 必须实测**（原作者钉过「别把估计当实测」） |
| 4 | **`--dream-every` 补峰时抑制** | 2–4 h | 0 | 触发器已有，缺 `dsh-meow-memory` 那套峰时/分轮/反思遮蔽 |
| 5 | **§9 命名节点 + 内容指纹** | 3–5 h | 0 | 线性分叉已做；缺 `name` 字段 + `hash(card+冷切片+history)` |
| 6 | **四种系统实际测试** | 1 天 | 0 | 在能拿到的系统上各跑一遍 harness + 插件 + `verify`，把「跑得起来」从一台机器的经验变成四份记录 |
| 7 | **各大 AI 平台的实际适配与验收** | 1–2 天 | 视平台 | `OPENAI_COMPAT` 已有 `mimo / minimax / dashscope`，**逐个平台接上、跑一轮、记 usage 映射与命中率**，把「能接」变成「验过」 |

**①② 是「卡在钱」，③ 卡在「不能猜」，④⑤ 纯代码。**

---

## 2. **难以完成**的（会花钱 / 交不了 / 是别人的内部）

| 项 | 为什么 |
|---|---|
| **LongMemEval 阶段③④** | ¥8.7 / ¥47，**原作者明确搁置** |
| **四平台冒烟** | **无设备**（Windows/macOS/iOS），交不了 |
| **挖 DSH 内部机制** | `gsa_fork` ② 卡在「工具派发不稳定」，**是 DSH 侧问题，不是 GSA 的验收项**；原作者按止损线收口 |
| **`src/` 独立会话外壳** | **先问要不要做** —— 接受依赖 DSH 就直接消失（见 §5） |

---

## 3. 怎么跑起来

```bash
git clone <repo> && cd general-super-agent

# 单测（离线，零成本）
cd experiments
PYTHONPATH=. python3 tests_p0.py          # 74
PYTHONPATH=. python3 tests_cli.py         # 8
PYTHONPATH=. python3 tests_image*.py      # 11+8+9+12+10
PYTHONPATH=. python3 tests_quota.py       # 13
PYTHONPATH=. python3 tests_foldsum.py     # 11
# 合计 156 / 9 套件

# 分叉语义基线（纯函数，零会话零模型零网络）
cd ../tests-fork && ./run.sh               # 21 + 30

# 插件自测
cd ../dsh-plugin
node test.mjs     # 7/7（自包含，干净克隆也能跑）
node verify.mjs   # 工作区 6/6；**干净克隆会打 SKIP** —— 它要 DSH 运行时的
                  # @deepseek-ai/*（仓库不带），缺依赖时 exit 0 并说明原因，不是失败
```

**跑真 API 前必须过闸门**（会锁号）：
```bash
cd experiments
python3 quota_guard.py --model <模型> --turns <N>
# 额度未知 → 一律拒绝；要放行必须显式 --limit <数字>
```

---

## 4. 三条「离线全绿 ≠ 装得上」的教训（都是真踩过的）

1. **打桩 ctx 测不出来** —— 裸读 `ctx.tools` / `ctx.remote` 在真 Cordis 里抛
   `cannot get property without inject`；要用 `ctx.get(...)`
2. **写了没提交 = 不存在** —— `fold-summarize` 只在工作区，外部核审判「全仓 0 命中」，他说得对
3. **静默失效比报错更糟** —— `ask()` 不重试 → 136/150 撞 DNS 全废；
   anthropic 走 OpenAI 代码 → 404 被吞 → 悄悄截 32 字

**⇒ 每件做完「先跑再报」，commit message 写清是「就位」还是「验收通过」。**

---

## 5. 三个大方向的判断（省你重新想）

### `src/` 独立会话外壳 —— **先问要不要做**
DSH 已有 append-only 日志、`data.fork`、崩溃恢复、sha256 导出。
**接受依赖 DSH → 这件直接消失**；要真独立 = 重写一个别人做完的子系统，**月级无捷径**。

### §9 完整 DAG —— **压不到小时级，但能压到 2–3 天**
DSH 自己写了「**fork 之外没有会话树**」。接受「线性 + 命名」可拿到 80% 价值；
多路树要么 GSA 自己记账（崩了自己恢复），要么等宿主原生支持。

### 真正决定项目成立不成立的**不是功能**
billion-context 自己的静默对照是 **−62%**，解释是「**大部分收益来自判断内容，不是压缩**」。
GSA 现在的数据（省 66.7% / 50.9%）**没有区分这两种机制** ——
**缺的是「判断内容但不压缩」那一臂**。加它比补任何功能都重要。

---

## 6. 已验证的资产（可直接复用）

| 资产 | 位置 | 状态 |
|---|---|---|
| **价目表与实算公式** | `provenance/2026-01-01-价目表与成本口径.md` | `100/2/200`（MiMo），有复算脚本 |
| **额度闸门** | `experiments/quota_guard.py` + `tests_quota.py` 13 条 | 单位不混算、未知即拒 |
| **分叉语义基线** | `tests-fork/`（21+30 条） | turn-end 正例 + mid-turn 反例 |
| **隔离测试环境** | `tests-fork/b-env/` | 假 provider + 两阶段脚本 + profile 配置 |
| **LongMemEval 适配器** | `benchmarks/longmemeval/` | 500 题已下（不入仓），阶段①②已跑 |
| **缺口清单** | `provenance/2026-01-01-README缺口清单-给WorkBuddy.md` | A–F 已闭合，附闭合状态 |

---

## 7. 沟通约定（原作者的规矩）

- **数字必须给 `r` / `r*` / `Δ` 符号与轮次**，标 `n` 与价目结构；不外推
- **不把估计当实测** —— 没跑过的写 `未核`
- **append-only**：provenance 不改不删旧条目，更正用追加
- **commit message 写清状态**：「钩子就位、待回归」≠「验收通过」
