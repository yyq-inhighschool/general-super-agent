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
 *   R1 折叠不再拆散 assistant(tool_call) ↔ tool(result) 配对：
 *      cut 对齐到最近的完整 tool 组起点，并按 tool_call_id 双向校验无孤儿；
 *      无法核对归属或对齐后省不下足够 token 时放弃折叠（保守）。
 *   R2 折叠摘要不含细节，模型可能因此答错
 *      → 固定文案明确写"工具结果已折叠，需要时请重跑该操作"，由 probe 验收兜底；
 *      B4 冷日志 recall 仍未交付，所以说明只是面包屑，不是记忆。
 *   R3 折叠说明必须固定文案、不写动态 token 数，且锚点不落进冻结前缀 A
 *      → 否则每次折叠都会改写 A 后第一条，打穿 warm prefix cache。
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

/**
 * 固定折叠说明：绝不写动态条数或 token 数。
 * 锚点在冻结前缀 A 之后第一条，每轮字节必须完全一致，否则整段 warm cache 失效。
 * 结尾明确写出缺了什么、怎么补，避免模型把被折走的工具结果当作"从未发生"。
 */
const FOLD_NOTICE =
  "[GSA 折叠] 较早的对话与工具结果已归档，本轮不随附。" +
  "工具结果已折叠，需要时请重跑该操作；未随附前不要臆造细节。";

/** 从 assistant 消息里抽 tool_call id（兼容数组字段与 content block） */
function toolCallIds(m) {
  if (!m || m.role !== "assistant") return [];
  const ids = [];
  const collect = (arr) => {
    if (!Array.isArray(arr)) return;
    for (const c of arr) {
      const id = c && (c.id ?? c.callId ?? (c.function && c.function.call_id));
      if (typeof id === "string" && id) ids.push(id);
    }
  };
  collect(m.toolCalls);
  collect(m.tool_calls);
  if (Array.isArray(m.content)) {
    for (const b of m.content) {
      if (!b || (b.type !== "tool_call" && b.type !== "toolCall")) continue;
      const id = b.id ?? b.callId ?? (b.toolCall && b.toolCall.id);
      if (typeof id === "string" && id) ids.push(id);
    }
  }
  return ids;
}

/** 从 tool 消息里抽 tool_call_id（兼容 DSH 的 source.callId） */
function toolResultId(m) {
  if (!m || m.role !== "tool") return null;
  const id = m.toolCallId ?? m.tool_call_id ?? m.callId
    ?? (m.source && m.source.kind === "tool" ? m.source.callId : undefined);
  return typeof id === "string" && id ? id : null;
}

/**
 * 把 [start, end) 切成"完整组"的边界数组。
 * 一个 assistant(tool_calls) 与其后紧随的对应 tool 结果合成一组；其余消息各自成组。
 * cut 只能落在边界上，因此不会把配对劈成两半。
 */
function groupBoundaries(msgs, start, end) {
  const bounds = [start];
  let i = start;
  while (i < end) {
    const ids = toolCallIds(msgs[i]);
    if (ids.length) {
      const want = new Set(ids);
      let j = i + 1;
      while (j < end && msgs[j] && msgs[j].role === "tool") {
        const rid = toolResultId(msgs[j]);
        // 归属无法核对的 tool 结果不吞进本组，留给 pairingsValid 保守放弃
        if (!rid || !want.has(rid)) break;
        want.delete(rid);
        j++;
      }
      i = j;
    } else {
      i += 1;
    }
    bounds.push(i);
  }
  return bounds;
}

/** 双向校验一段内 tool_call 与 tool_result 一一对应，无孤儿 */
function pairingsValid(msgs, from, to) {
  const calls = new Map();
  const results = new Map();
  for (let i = from; i < to; i++) {
    const m = msgs[i];
    if (!m) continue;
    if (m.role === "tool") {
      const rid = toolResultId(m);
      if (!rid) return false;       // 无 id 可核对 → 保守放弃
      results.set(rid, (results.get(rid) || 0) + 1);
    }
    for (const id of toolCallIds(m)) calls.set(id, (calls.get(id) || 0) + 1);
  }
  for (const [id, n] of calls) if ((results.get(id) || 0) !== n) return false;
  for (const [id, n] of results) if ((calls.get(id) || 0) !== n) return false;
  return true;
}

/**
 * 核心变换。
 * @param {object} options  GenerateOptions（DSH 下是 deep-frozen，**绝不原地改**）
 * @param {object} cfg
 *   - thresholdTokens   超过才折叠（默认 6000，对应 cap 8000 的 75%）
 *   - keepRecent        保留最近多少条（默认 24）
 *   - enabled           总开关（对应 §9 / --gsa）
 *   - frozenPrefixCount 冻结前缀 A 占多少条消息；折叠说明锚在其后，绝不落进 A（默认 0）
 *   - minSavingTokens   折叠至少要省下多少估算 token 才做（默认 100）
 * @returns {object} 新的 options（未触发时返回原对象，零开销）
 */
export function gsaTransform(options, cfg = {}) {
  const {
    thresholdTokens = 6000,
    keepRecent = 24,
    enabled = true,
    frozenPrefixCount = 0,
    minSavingTokens = 100,
  } = cfg;

  if (!enabled) return options;                       // §9：关掉就原样发
  const msgs = options?.messages;
  if (!Array.isArray(msgs) || msgs.length === 0) return options;

  const total = estMessages(msgs);

  // ── ② 懒注入：无论折不折叠，只要内容多，就补一条指针 ──
  //    指针必须放在**最后**（尾部），不能插进前缀，否则打穿缓存。
  const needPointer = total > thresholdTokens;

  // ── ① 折叠：超阈值、cut 对齐完整 tool 配对、双向无孤儿、且真省得下 ──
  const floor = Math.max(0, Math.min(Math.trunc(frozenPrefixCount), msgs.length));
  let folded = null;
  let cut = -1;
  const rawCut = msgs.length - keepRecent;

  if (total > thresholdTokens && rawCut > floor) {
    const bounds = groupBoundaries(msgs, floor, msgs.length)
      .filter((b) => b > floor && b < msgs.length)
      // 取离原切点最近的完整组边界；等距时优先向下（少折）
      .sort((a, b) => (Math.abs(a - rawCut) - Math.abs(b - rawCut)) || (a - b));
    for (const b of bounds) {
      const saving = estMessages(msgs.slice(floor, b)) - est(FOLD_NOTICE);
      if (saving >= minSavingTokens
          && pairingsValid(msgs, floor, b)
          && pairingsValid(msgs, b, msgs.length)) {
        cut = b;
        folded = { role: "user", content: mkContent(msgs[0], FOLD_NOTICE) };
        break;
      }
    }
  }

  const next = folded
    ? [...msgs.slice(0, floor), folded, ...msgs.slice(cut)]
    : msgs;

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
