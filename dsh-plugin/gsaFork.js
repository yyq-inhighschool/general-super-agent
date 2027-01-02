/**
 * gsa_fork —— 按「第 N 轮结束」分叉当前会话（§9 的插件级轻量实现）。
 *
 * ## 为什么不直接调 `source.data.fork()`
 * 那是 store 层，绕过 controller 的三件事：`allowMigration` 检查、
 * `workspace.attachSession(childId)`（不进会话列表）、`meta` 归一化。
 * **必须走 `ctx.remote.session.fork()`。**
 *
 * ## 接口原文（读自运行时，非转述）
 *   api-catalog.ts:  `@Remote('fork') fork(request: SessionForkRequest): Promise<SessionForkValue>`
 *   index.ts:80:     「Host service backing the generated `ctx.remote.session` namespace」
 *   types.ts:253:    `SessionForkRequest { sessionId; atSeq?; allowMigration?; origin?: 'side' }`
 *                    `atSeq` 注释：**「Exact inclusive source event seq;
 *                    omission selects the latest completed-turn prefix.」**
 *   sessionQuery:    `observeSession(sessionId, options) → SessionObservation`（读 events）
 *
 * ## 三道硬校验（外部核审钉的）
 *   1. `events[seq]?.seq === seq` —— seq 必须是存在的事件（宿主也查，但我们先查，给可读原因）
 *   2. `type === 'turn/end'` —— **宿主对 mid-turn 是「接受 + 合成 closers」**，
 *      而合成 closers 会产出 `tool/result`，**那会进 messages、改掉子会话 prompt**。
 *      所以边界必须由我们自己卡死（证据见 tests-fork/ 反例组）。
 *   3. `allowMigration: false` —— 默认 true 时旧会话可能先迁移，子前缀就不再与父逐字节一致。
 *
 * ## origin
 * 默认**不传**（普通 child）。要贴 §9.2 侧对话语义才显式传 `origin:'side'`，
 * 但注意两条硬限制：不能从 subagent fork、side 不能嵌套 side。
 * 「不回写主会话」由独立 sessionId 天然保证，不依赖 origin。
 */

/** 宿主错误码 → 人话（不要把原始 RemoteError 直接甩给模型） */
function humanize(err) {
  const code = err && (err.code || (err.data && err.data.code)) || "";
  const msg = String((err && err.message) || err);
  if (code === "session/migration-required" || msg.includes("migration-required")) {
    return "源会话需要迁移，GSA 不自动迁移：请先在 DSH 里打开该会话完成迁移，再分叉。";
  }
  if (code === "session/not-found" || msg.includes("not found")) {
    return "源会话不存在（可能已归档或已被清理）。";
  }
  if (code === "session/fork-unavailable") return msg;
  if (code === "gateway/bad-request") return msg;
  return msg.slice(0, 300);
}

/**
 * 在事件序列里找「第 turn 轮的结束事件」的 seq。
 *
 * 判定用的是宿主同款语义（commands.ts:74 `latestCompletedPrefixBoundary`）：
 * 结束事件是 `type === 'turn/end'` 且 `data.turn === turn`。
 *
 * @returns {{ok:true, seq:number} | {ok:false, reason:string}}
 */
export function findTurnEndSeq(events, turn) {
  if (!Array.isArray(events)) return { ok: false, reason: "读不到源会话事件" };
  if (!Number.isInteger(turn) || turn < 1) {
    return { ok: false, reason: `turn 必须是 ≥1 的整数，收到 ${JSON.stringify(turn)}` };
  }
  const hits = events.filter((e) => e.type === "turn/end" && e.data && e.data.turn === turn);
  if (hits.length === 0) {
    const closed = events.filter((e) => e.type === "turn/end").map((e) => e.data.turn);
    const lastTurn = events.reduce((m, e) => (e.data && typeof e.data.turn === "number"
      ? Math.max(m, e.data.turn) : m), 0);
    return {
      ok: false,
      reason: closed.includes(turn)
        ? `第 ${turn} 轮出现多于一个 turn/end（${hits.length} 个）——事件序列异常，拒绝分叉`
        : `第 ${turn} 轮未闭合（没有 turn/end）。已闭合的轮：[${closed.join(", ") || "无"}]；`
          + `日志里最后出现的轮号是 ${lastTurn}。请等该轮结束后再分叉，或改用已闭合的轮。`,
    };
  }
  if (hits.length > 1) {
    return { ok: false, reason: `第 ${turn} 轮有 ${hits.length} 个 turn/end，不唯一，拒绝分叉` };
  }
  const seq = hits[0].seq;
  // 三道硬校验之一：seq 必须真的是该位置的事件（宿主用 events[boundary]?.seq !== boundary 判）
  if (events[seq]?.seq !== seq) {
    return { ok: false, reason: `事件 seq 不连续（期望 ${seq} 实际 ${events[seq]?.seq}），拒绝分叉` };
  }
  return { ok: true, seq };
}

/**
 * 执行分叉。`origin` 缺省不传；`allowMigration` 恒 false（不静默迁移）。
 *
 * @param {object} deps
 * @param {object} deps.ctx        cordis context
 * @param {string} deps.sessionId  源会话 id
 * @param {number} deps.turn       目标轮（1-based）
 * @returns {Promise<object>} 工具输出
 */
export async function gsaFork({ ctx, sessionId, turn }) {
  if (!sessionId) return { ok: false, code: "E_NO_SESSION", forked: false, childId: "", sessionId,
    turn: turn ?? 0, atSeq: -1, text: "拿不到当前会话 id，无法分叉。" };

  // ── 读源会话事件（sessionQuery.observeSession，commands.ts:247 同款）──
  let observation;
  try {
    const q = typeof ctx.get === "function" ? ctx.get("sessionQuery") : undefined;
    if (!q || typeof q.observeSession !== "function") {
      return { ok: false, code: "E_NO_SESSION_QUERY", forked: false, childId: "", sessionId,
        turn, atSeq: -1, text: "ctx.sessionQuery 不可用，读不到源会话事件。" };
    }
    observation = await q.observeSession(sessionId);
  } catch (e) {
    return { ok: false, code: "E_OBSERVE_FAILED", forked: false, childId: "", sessionId,
      turn, atSeq: -1, text: `读取源会话失败：${humanize(e)}` };
  }

  const events = observation.events ?? [];
  const mapped = findTurnEndSeq(events, turn);
  if (!mapped.ok) {
    return { ok: false, code: "E_BAD_BOUNDARY", forked: false, childId: "", sessionId,
      turn, atSeq: -1, text: mapped.reason };
  }

  // ── 走 controller 的 Remote（不走 store 层）──
  try {
    // 取 controller 有两条路，**都不能裸读 ctx.remote**：
    //   裸读会抛「cannot get property "remote" without inject」（打桩 ctx 看不出来，
    //   隔离实例真跑才炸 —— B 路径两轮各抓到一次）。
    //   ① ctx.get('sessionController') —— 服务本体，`@Remote('fork')` 标注的就是它
    //   ② ctx.remote.session —— 生成的 Remote 命名空间（要 inject，拿不到就跳过）
    let forkFn;
    const ctl = typeof ctx.get === "function" ? ctx.get("sessionController") : undefined;
    if (ctl && typeof ctl.fork === "function") forkFn = ctl.fork.bind(ctl);
    else {
      let ns;
      try { ns = ctx.remote && ctx.remote.session; } catch { ns = undefined; }
      if (ns && typeof ns.fork === "function") forkFn = ns.fork.bind(ns);
    }
    if (!forkFn) {
      return { ok: false, code: "E_NO_REMOTE", forked: false, childId: "", sessionId,
        turn, atSeq: mapped.seq, text: "拿不到 sessionController.fork / ctx.remote.session.fork。" };
    }
    const value = await forkFn({
      sessionId,
      atSeq: mapped.seq,
      allowMigration: false,     // 恒 false：要「子前缀与父逐字节一致」就不能让它静默迁移
      // origin 不传 → 普通 child；side 的两条限制（不能从 subagent、不能嵌套）因此不触发
    });
    const childId = value && value.sessionId;
    if (!childId) {
      return { ok: false, code: "E_NO_CHILD", forked: false, childId: "", sessionId,
        turn, atSeq: mapped.seq, text: "fork 调用返回但没有 sessionId。" };
    }
    return {
      ok: true, code: "", forked: true, childId,
      turn, atSeq: mapped.seq, sessionId,
      text: `已按第 ${turn} 轮结束分叉（atSeq=${mapped.seq}，闭区间）。`
        + `子会话 ${childId} 已进工作区会话列表，可直接打开。`
        + `继承 [0..${mapped.seq}]，未做迁移（allowMigration=false），子前缀与父逐字节一致。`,
    };
  } catch (e) {
    return { ok: false, code: "E_FORK_FAILED", forked: false, childId: "", sessionId,
      turn, atSeq: mapped.seq, text: `分叉失败：${humanize(e)}` };
  }
}
