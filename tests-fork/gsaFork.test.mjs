/**
 * gsa_fork 工具本体的离线单测。
 *
 * 与 fork.test.mjs 的分工：
 *   fork.test.mjs  → DSH 纯函数的语义基线（21 条，正例 + 反例）
 *   本文件          → **工具本体**：turn→seq 映射、三道硬校验、迁移拒绝、Remote 打桩
 *
 * 21/21 不代表工具对 —— 工具一次都没被调过，所以要有这一组。
 * 零会话、零模型、零网络：Remote 与 sessionQuery 全部打桩。
 */
import { findTurnEndSeq, gsaFork } from "../dsh-plugin/gsaFork.js";

let oks = 0, fails = 0;
function check(name, cond, detail = "") {
  if (cond) { oks++; console.log(`  ✅ ${name}`); }
  else { fails++; console.log(`  ❌ ${name}  ${detail}`); }
}

const ev = (type, seq, data) => ({ type, seq, time: 1700000000000 + seq, data });

/** 与 fork.test.mjs 同构的 3 轮 fixture（seq 从 0 连续） */
function fixture() {
  const callId = "call-1";
  return [
    ev("turn/start", 0, { turn: 1 }), ev("step/start", 1, { turn: 1, step: 0 }),
    ev("user/message", 2, { id: "m1", content: [{ type: "text", text: "T1问" }],
        source: { kind: "user" }, role: "user" }),
    ev("assistant/message", 3, { turn: 1, step: 0,
        message: { id: "a1", role: "assistant", content: [{ type: "text", text: "T1答" }],
                   source: { kind: "model", provider: "p", model: "m" } }, stream: [] }),
    ev("step/end", 4, { turn: 1, step: 0 }),
    ev("turn/end", 5, { turn: 1, reason: { kind: "completed" } }),
    ev("turn/start", 6, { turn: 2 }), ev("step/start", 7, { turn: 2, step: 0 }),
    ev("user/message", 8, { id: "m2", content: [{ type: "text", text: "T2问" }],
        source: { kind: "user" }, role: "user" }),
    ev("assistant/message", 9, { turn: 2, step: 0,
        message: { id: "a2", role: "assistant",
                   content: [{ type: "text", text: "调用" },
                             { type: "tool-call", id: callId, name: "probe", arguments: "{}" }],
                   source: { kind: "model", provider: "p", model: "m" } }, stream: [] }),
    ev("tool/call", 10, { turn: 2, step: 0, callId, name: "probe", arguments: "{}" }),
    ev("tool/result", 11, { turn: 2, step: 0,
        message: { id: "t1", role: "tool", content: [{ type: "text", text: "TOOL-OK" }],
                   source: { kind: "tool", callId }, toolCallId: callId } }),
    ev("assistant/message", 12, { turn: 2, step: 0,
        message: { id: "a3", role: "assistant", content: [{ type: "text", text: "T2答" }],
                   source: { kind: "model", provider: "p", model: "m" } }, stream: [] }),
    ev("step/end", 13, { turn: 2, step: 0 }),
    ev("turn/end", 14, { turn: 2, reason: { kind: "completed" } }),
    ev("turn/start", 15, { turn: 3 }), ev("step/start", 16, { turn: 3, step: 0 }),
    ev("user/message", 17, { id: "m3", content: [{ type: "text", text: "T3问" }],
        source: { kind: "user" }, role: "user" }),
    ev("assistant/message", 18, { turn: 3, step: 0,
        message: { id: "a4", role: "assistant", content: [{ type: "text", text: "T3答" }],
                   source: { kind: "model", provider: "p", model: "m" } }, stream: [] }),
    ev("step/end", 19, { turn: 3, step: 0 }),
    ev("turn/end", 20, { turn: 3, reason: { kind: "completed" } }),
  ];
}

/** 打桩 ctx：sessionQuery 读 fixture，remote.session.fork 记录入参并回 childId */
function stubCtx(events, { forkImpl } = {}) {
  const calls = [];
  const ctx = {
    // 工具优先走 ctx.get('sessionController')（真 Cordis 里 ctx.remote 要 inject）
    get(name) {
      if (name === "sessionQuery") return { observeSession: async () => ({ events, header: {} }) };
      if (name === "sessionController") return {
        fork: async (req) => {
          calls.push(req);
          if (forkImpl) return forkImpl(req);
          return { sessionId: "session-child-0001" };
        },
      };
      return undefined;
    },
  };
  return { ctx, calls };
}

const FX = fixture();

console.log("\n══ ① 第 N 轮映射（turn → turn/end 的 seq）══");
check("turn 1 → seq 5", findTurnEndSeq(FX, 1).seq === 5, JSON.stringify(findTurnEndSeq(FX, 1)));
check("turn 2 → seq 14", findTurnEndSeq(FX, 2).seq === 14, JSON.stringify(findTurnEndSeq(FX, 2)));
check("turn 3 → seq 20", findTurnEndSeq(FX, 3).seq === 20, JSON.stringify(findTurnEndSeq(FX, 3)));
check("1-based：turn 0 拒绝", findTurnEndSeq(FX, 0).ok === false);
check("非整数拒绝", findTurnEndSeq(FX, 1.5).ok === false);
check("turn 4（超出范围）拒绝并说明未闭合",
  findTurnEndSeq(FX, 4).ok === false && findTurnEndSeq(FX, 4).reason.includes("未闭合"));

console.log("\n══ ② 轮未闭合的拒绝（工具必须自己卡，不能交给宿主）══");
// 只有 turn/start 没有 turn/end 的半截轮
const halfTurn = [...FX,
  ev("turn/start", 21, { turn: 4 }), ev("step/start", 22, { turn: 4, step: 0 }),
  ev("user/message", 23, { id: "m4", content: [{ type: "text", text: "T4问" }],
      source: { kind: "user" }, role: "user" })];
const r4 = findTurnEndSeq(halfTurn, 4);
check("第 4 轮（半截）拒绝", r4.ok === false);
check("拒绝文案给出已闭合的轮", r4.reason.includes("[1, 2, 3]"), r4.reason);
check("拒绝文案说明最后出现的轮号", r4.reason.includes("4"), r4.reason);

console.log("\n══ ③ seq 连续性硬校验 ══");
const broken = FX.map((e) => (e.seq === 14 ? { ...e, seq: 99 } : e));
const rb = findTurnEndSeq(broken, 2);
check("seq 与位置不符 → 拒绝", rb.ok === false && rb.reason.includes("不连续"), rb.reason);

console.log("\n══ ④ 工具本体：正常路径 ══");
{
  const { ctx, calls } = stubCtx(FX);
  const out = await gsaFork({ ctx, sessionId: "session-src", turn: 2 });
  check("ok=true", out.ok === true, out.text);
  check("返回 childId", out.childId === "session-child-0001");
  check("返回 atSeq=14", out.atSeq === 14, String(out.atSeq));
  check("返回 forkedFrom/sessionId 溯源", out.sessionId === "session-src");
  check("文案说明闭区间与未迁移",
    out.text.includes("闭区间") && out.text.includes("allowMigration=false"), out.text);
  check("调用的是 Remote（不是 store 层）", calls.length === 1);
  check("入参 atSeq=14", calls[0].atSeq === 14, JSON.stringify(calls[0]));
  check("入参 allowMigration=false（恒定）", calls[0].allowMigration === false, JSON.stringify(calls[0]));
  check("入参**不传** origin（普通 child，避开 side 两条限制）",
    !("origin" in calls[0]), JSON.stringify(calls[0]));
  check("入参带 sessionId", calls[0].sessionId === "session-src");
}

console.log("\n══ ⑤ 迁移拒绝（收到 migration-required 必须报人话，不静默放行）══");
{
  const { ctx, calls } = stubCtx(FX, {
    forkImpl: () => { const e = new Error("session/migration-required"); e.code = "session/migration-required"; throw e; },
  });
  const out = await gsaFork({ ctx, sessionId: "session-src", turn: 1 });
  check("ok=false", out.ok === false, out.text);
  check("文案点名「需要迁移」", out.text.includes("需要迁移"), out.text);
  check("文案说明 GSA 不自动迁移", out.text.includes("不自动迁移"), out.text);
  check("没有产生 child", out.forked === false && out.childId === "");
}

console.log("\n══ ⑥ 边界拒绝发生在调 Remote **之前**（不浪费一次 fork 调用）══");
{
  const { ctx, calls } = stubCtx(FX);
  const out = await gsaFork({ ctx, sessionId: "session-src", turn: 99 });
  check("ok=false", out.ok === false, out.text);
  check("文案说明未闭合", out.text.includes("未闭合"), out.text);
  check("Remote 一次都没被调", calls.length === 0, `calls=${calls.length}`);
}

console.log("\n══ ⑦ 缺依赖时的降级（不抛异常）══");
{
  const out1 = await gsaFork({ ctx: {}, sessionId: "s", turn: 1 });
  check("无 sessionQuery → E_NO_SESSION_QUERY", out1.code === "E_NO_SESSION_QUERY", out1.code);
  const out2 = await gsaFork({ ctx: { get: () => ({ observeSession: async () => ({ events: FX }) }) },
                               sessionId: "s", turn: 1 });
  check("无 ctx.remote.session → E_NO_REMOTE", out2.code === "E_NO_REMOTE", out2.code);
  const out3 = await gsaFork({ ctx: {}, sessionId: "", turn: 1 });
  check("无 sessionId → E_NO_SESSION", out3.code === "E_NO_SESSION", out3.code);
}

console.log(`\n${fails === 0 ? "✅" : "❌"} ${oks} 通过 / ${fails} 失败`);
process.exit(fails === 0 ? 0 : 1);
