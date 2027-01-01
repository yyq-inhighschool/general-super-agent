/**
 * ═══════════════════════════════════════════════════════════════
 * GSA 出口探针（只读）· @local/gsa-probe
 * ═══════════════════════════════════════════════════════════════
 *
 * 【中文契约】
 *
 * 一句话：**每次模型调用，记下「发出去的结构」和「真实 usage」，一个字都不改。**
 *
 * ── 为什么要它 ────────────────────────────────────────────
 *   GSA 的全部主张都关于「出口」，但我们手上所有数据都是
 *   `experiments/` 里 harness 自己发的 —— **不是 DSH 发的**。
 *   DSH 有自己的 system prompt、工具表、消息格式，缓存行为未必一样。
 *   没有这份数据，「出口裁剪值不值得做」就没有依据。
 *
 * ── 硬规矩 ────────────────────────────────────────────────
 *   1. **只读**：不改写 `options`，不改写任何 chunk，原样 `yield* next()`。
 *      理由见 DSH `llm/stream` 文档：
 *      「LOOP-built request … deep-frozen … **listeners read it, never rewrite it**」
 *   2. **只记尺寸，不记内容**：不落 prompt 文本、不落工具入参、不落密钥。
 *      只记 provider / model / purpose / 消息条数与角色分布 / 字符数 / usage。
 *   3. **失败不影响主流程**：记日志出错就吞掉，绝不让探针把请求搞挂。
 *
 * ── 产出 ──────────────────────────────────────────────────
 *   一行一个 JSON（JSONL），字段：
 *   { ts, provider, model, purpose, purposeSource,
 *     systemChars, messageCount, roles, messageChars,
 *     usage: { promptTokens, cachedTokens, cacheWriteTokens, completionTokens },
 *     elapsedMs }
 *
 * ── 验收 ──────────────────────────────────────────────────
 *   装上后正常对话一轮，日志里应出现 1 行且 `usage.promptTokens > 0`；
 *   关掉插件后对话行为与用量**完全不变**（因为它什么都不改）。
 *
 * 依据：GSA-可验证清单.md §3；docs/V1_CONTRACT.md §8.1 双字段探针。
 */
import fs from "node:fs";
import path from "node:path";

/** 日志落盘位置：可用环境变量覆盖；默认进工作区（手机侧可取） */
const LOG_PATH =
  process.env.GSA_PROBE_LOG || "/root/projects/gsa-probe-log.jsonl";

/** 每行最多记多少字符的字段（防日志爆掉；这里本来就不记内容） */
const safe = (v) => (v == null ? null : String(v).slice(0, 64));

function summarizeMessages(messages) {
  if (!Array.isArray(messages)) return { count: 0, roles: {}, chars: 0 };
  const roles = {};
  let chars = 0;
  for (const m of messages) {
    const r = (m && m.role) || "(none)";
    roles[r] = (roles[r] || 0) + 1;
    // 只累加长度，不保存内容
    if (m && typeof m.content === "string") chars += m.content.length;
    else if (Array.isArray(m.content)) {
      for (const c of m.content) {
        if (c && typeof c.text === "string") chars += c.text.length;
      }
    }
  }
  return { count: messages.length, roles, chars };
}

function usageOf(chunk) {
  const u = chunk && chunk.usage;
  if (!u) return null;
  return {
    promptTokens: u.promptTokens ?? u.prompt_tokens ?? null,
    cachedTokens: u.cacheReadTokens ?? u.cachedTokens ?? u.prompt_tokens_details?.cached_tokens ?? null,
    cacheWriteTokens: u.cacheWriteTokens ?? u.cache_write_tokens ?? null,
    completionTokens: u.completionTokens ?? u.completion_tokens ?? null,
  };
}

function append(rec) {
  try {
    fs.mkdirSync(path.dirname(LOG_PATH), { recursive: true });
    fs.appendFileSync(LOG_PATH, JSON.stringify(rec) + "\n", { mode: 0o600 });
  } catch {
    /* 探针失败绝不影响主流程 */
  }
}

export default function apply(ctx) {
  ctx.on("llm/stream", async function* gsaProbeStream(options, next) {
    const t0 = Date.now();
    const summary = summarizeMessages(options && options.messages);

    // 只读：结构记下来，options 原样不动
    const head = {
      ts: new Date(t0).toISOString(),
      provider: safe(options?.provider),
      model: safe(options?.model),
      purpose: safe(options?.purpose),
      purposeSource: safe(options?.purposeSource),
      systemChars:
        typeof options?.system === "string" ? options.system.length : null,
      messageCount: summary.count,
      roles: summary.roles,
      messageChars: summary.chars,
      toolCount: Array.isArray(options?.tools) ? options.tools.length : 0,
      usage: null,
      elapsedMs: null,
    };

    let usage = null;
    try {
      for await (const chunk of next()) {
        const u = usageOf(chunk);
        if (u) usage = u; // 取最后一次（usage chunk 通常在末尾）
        yield chunk;
      }
    } finally {
      head.usage = usage;
      head.elapsedMs = Date.now() - t0;
      append(head); // ← 即使上面抛错也记（finally）
    }
  });
}
