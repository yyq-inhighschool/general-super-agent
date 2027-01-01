/**
 * GSA 出口变换（纯函数，无副作用，可单测）
 *
 * 【做两件事】
 *   ① 折叠裁剪：messages 超阈值时，把最老的一段压成一条归档说明
 *   ② 懒注入  ：末尾追加一条指针，告诉模型"更早的内容已归档、按需追问"
 *
 * 【为什么能省钱】（昨天实测）
 *   未命中的 83.2% 来自每轮必发的尾部内容。把它换成一条几十 token 的指针，
 *   200 轮下 G 从 33,774,556 Credits 降到 9,898,640，**比纯 append-only 便宜 6.71%**。
 *
 * 【明确不做】（MVP 边界，别扩）
 *   - 不做冷日志 recall（需要 harness 的 cold log 机器）
 *   - 不做完整 A→B→D→C 重排（DSH 的 system/messages 分离，重排收益未验证）
 *   - 不碰图片块、工具块（折叠时整条保留，不拆 content）
 *
 * 【已知风险 —— 留给人类决定，不在这版解决】
 *   R1 折叠可能拆散 assistant(tool_call) ↔ tool(result) 配对
 *      → 本版只在"折叠段内不含 tool 角色"时才折，否则放弃折叠（保守）
 *   R2 折叠摘要不含细节，模型可能因此答错
 *      → 指针文案明确要求"未追问前不要臆造"，并由 probe 验收兜底
 */

/** 估算 token：与 harness 的 char 模式一致（1 字符 ≈ 0.6 token，仅作护栏） */
export function est(s) {
  if (!s) return 0;
  return Math.max(1, Math.round(String(s).length * 0.6));
}

/** 整条消息的文本量（content 可能是 string 或 block 数组） */
export function msgChars(m) {
  if (!m) return 0;
  const c = m.content;
  if (typeof c === "string") return c.length;
  if (Array.isArray(c)) {
    let n = 0;
    for (const b of c) {
      if (b && typeof b.text === "string") n += b.text.length;
      else if (b && b.type) n += 8; // 非文本块按占位算，避免被误判为"空"
    }
    return n;
  }
  return 0;
}

/** 一段消息的总估算 token */
export function estMessages(msgs) {
  if (!Array.isArray(msgs)) return 0;
  let n = 0;
  for (const m of msgs) n += est(msgText(m));
  return n;
}

function msgText(m) {
  const c = m && m.content;
  if (typeof c === "string") return c;
  if (Array.isArray(c)) return c.map((b) => (b && b.text) || "").join("\n");
  return "";
}

/**
 * 造文本 content，**形状跟随样板消息**。
 *
 * DSH 的 `RequestMessage.content` 是 `ContentBlock[]`（`{type:'text',text}`），
 * 本文件单测用纯字符串 —— 两种都得活。
 * 实测踩过（2027-01-01 e2e）：写死字符串 → DSH 侧 `content.some is not a function`。
 */
function mkContent(like, text) {
  const c = like && like.content;
  return Array.isArray(c) ? [{ type: "text", text }] : text;
}

/** 折叠段里有没有 tool 角色 —— 有就不折（见 R1） */
function hasToolRole(msgs) {
  return msgs.some((m) => m && m.role === "tool");
}

/**
 * 核心变换。
 * @param {object} options  GenerateOptions（DSH 下是 deep-frozen，**绝不原地改**）
 * @param {object} cfg
 *   - thresholdTokens  超过才折叠（默认 6000，对应 cap 8000 的 75%）
 *   - keepRecent       保留最近多少条（默认 24）
 *   - enabled          总开关（对应 §9 / --gsa）
 * @returns {object} 新的 options（未触发时返回原对象，零开销）
 */
export function gsaTransform(options, cfg = {}) {
  const {
    thresholdTokens = 6000,
    keepRecent = 24,
    enabled = true,
  } = cfg;

  if (!enabled) return options;                       // §9：关掉就原样发
  const msgs = options?.messages;
  if (!Array.isArray(msgs) || msgs.length === 0) return options;

  const total = estMessages(msgs);

  // ── ② 懒注入：无论折不折叠，只要内容多，就补一条指针 ──
  //    指针必须放在**最后**（尾部），不能插进前缀，否则打穿缓存。
  const needPointer = total > thresholdTokens;

  // ── ① 折叠：只在超阈值且折叠段安全时做 ──
  let folded = null;
  if (total > thresholdTokens && msgs.length > keepRecent + 4) {
    const cut = msgs.length - keepRecent;
    const oldSeg = msgs.slice(0, cut);
    if (!hasToolRole(oldSeg)) {                        // R1 保守：段内有 tool 就不折
      folded = {
        role: "user",
        content: mkContent(msgs[0],
          `[GSA 折叠] 上文 ${oldSeg.length} 条较早消息（约 ${estMessages(oldSeg)} token）` +
          `已归档，本轮不随附。需要其中细节时直接追问，未追问前不要臆造。`),
      };
    }
  }

  const next = folded ? [folded, ...msgs.slice(msgs.length - keepRecent)] : msgs;

  if (!needPointer && !folded) return options;         // 没变化 → 返回原对象

  const pointer = needPointer
    ? {
        role: "user",
        // ⚠️ 不要写「答未随附」—— 同轮 recall 可能已经把事实注入了，
        // 指针若叫模型说"没有"，会和注入自相矛盾（实测 T10 因此答错）。
        content: mkContent(msgs[0],
          `[GSA 懒注入] 本轮未随附全部历史（当前随附约 ${estMessages(next)} token）。` +
          `已随附或已回查的内容按其作答；确实没有的才答「未随附」，不要臆造。`),
      }
    : null;

  const out = pointer ? [...next, pointer] : next;

  // deep-frozen 的对象不能改，必须整体换新
  return { ...options, messages: out };
}

export default gsaTransform;
