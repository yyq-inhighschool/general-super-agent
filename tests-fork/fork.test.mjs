/**
 * gsa_fork 离线单测基线 —— turn-end 正例 + mid-turn 反例。
 *
 * 全部走纯函数：buildForkSeed / foldSurface / openTurnClosers / validateSessionLog
 * **零会话、零模型、零网络、零 token**。
 *
 * 四条设计约束（外部核审钉的）：
 *   1. fixture 先过 validateSessionLog，再谈 fork；seq 必须 = 数组下标、从 0 连续
 *   2. 3 轮、每轮唯一标记；fork 在第 2 轮 turn/end；断言子含 T1/T2 不含 T3
 *   3. 正例先逐事件比对（type/seq/data），再 foldSurface 比对 —— 两步各自成立
 *   4. 反例切在 tool/call ↔ tool/result 之间，断言合成 tool/result 且 prompt 变了
 *      —— 这是「为什么必须校验 turn-end」的可复跑证据
 */
import { buildForkSeed } from "./session/fork.ts";
import { openTurnClosers } from "./session/repair.ts";
import { foldSurface } from "./store/surface.ts";
import { validateSessionLog } from "./store/validation.ts";
import { deriveEventMessage } from "./session/surface.ts";

// ── 工具 ────────────────────────────────────────────────────────────
let fails = 0, oks = 0;
function check(name, cond, detail = "") {
  if (cond) { oks++; console.log(`  ✅ ${name}`); }
  else { fails++; console.log(`  ❌ ${name}  ${detail}`); }
}
const ev = (type, seq, data, extra = {}) =>
  ({ type, seq, time: 1700000000000 + seq, data, ...extra });

// ── fixture：3 轮，第 2 轮含 tool/call + tool/result ────────────────
// seq 必须从 0 连续（validation.ts:369：seed must be contiguous from 0）
function buildFixture() {
  const callId = "call-1";
  return [
    // ── T1（只有文本）
    ev("turn/start", 0, { turn: 1 }),
    ev("step/start", 1, { turn: 1, step: 0 }),
    ev("user/message", 2, {
      id: "m-t1", content: [{ type: "text", text: "MARKER-T1" }],
      source: { kind: "user" }, role: "user",
    }, { surfaceOp: "append" }),
    ev("assistant/message", 3, {
      turn: 1, step: 0,
      message: { id: "a-t1", role: "assistant", content: [{ type: "text", text: "T1-回答" }],
                 source: { kind: "model", provider: "test-route", model: "test-model" } },
      stream: [],
    }, { surfaceOp: "append" }),
    ev("step/end", 4, { turn: 1, step: 0 }),
    ev("turn/end", 5, { turn: 1, reason: { kind: "completed" } }),
    // ── T2（含 tool/call + tool/result）
    ev("turn/start", 6, { turn: 2 }),
    ev("step/start", 7, { turn: 2, step: 0 }),
    ev("user/message", 8, {
      id: "m-t2", content: [{ type: "text", text: "MARKER-T2" }],
      source: { kind: "user" }, role: "user",
    }, { surfaceOp: "append" }),
    ev("assistant/message", 9, {
      turn: 2, step: 0,
      message: { id: "a-t2", role: "assistant",
                 content: [
                   { type: "text", text: "T2要调工具" },
                   { type: "tool-call", id: callId, name: "probe", arguments: "{}" },
                 ],
                 source: { kind: "model", provider: "test-route", model: "test-model" } },
      stream: [],
    }, { surfaceOp: "append" }),
    ev("tool/call", 10, { turn: 2, step: 0, callId, name: "probe", arguments: "{}" }),
    ev("tool/result", 11, {
      turn: 2, step: 0,
      message: { id: "t-r1", role: "tool", content: [{ type: "text", text: "TOOL-OK" }],
                 source: { kind: "tool", callId }, toolCallId: callId },
    }, { surfaceOp: "append" }),
    ev("assistant/message", 12, {
      turn: 2, step: 0,
      message: { id: "a-t2b", role: "assistant", content: [{ type: "text", text: "T2-回答" }],
                 source: { kind: "model", provider: "test-route", model: "test-model" } },
      stream: [],
    }, { surfaceOp: "append" }),
    ev("step/end", 13, { turn: 2, step: 0 }),
    ev("turn/end", 14, { turn: 2, reason: { kind: "completed" } }),   // ← fork A 边界
    // ── T3（在 fork 之后，不该出现在子会话里）
    ev("turn/start", 15, { turn: 3 }),
    ev("step/start", 16, { turn: 3, step: 0 }),
    ev("user/message", 17, {
      id: "m-t3", content: [{ type: "text", text: "MARKER-T3" }],
      source: { kind: "user" }, role: "user",
    }, { surfaceOp: "append" }),
    ev("assistant/message", 18, {
      turn: 3, step: 0,
      message: { id: "a-t3", role: "assistant", content: [{ type: "text", text: "T3-回答" }],
                 source: { kind: "model", provider: "test-route", model: "test-model" } },
      stream: [],
    }, { surfaceOp: "append" }),
    ev("step/end", 19, { turn: 3, step: 0 }),
    ev("turn/end", 20, { turn: 3, reason: { kind: "completed" } }),   // ← latest 应指这里
  ];
}

// latestCompletedPrefixBoundary 的**本地复刻**（源码是 commands.ts:74 的私有函数，未导出）
// 原文：findLast(turn/end) 后继续吃独立事件，遇 turn/start / user/message(append) / agent/inbox/spliced 即止
function latestCompletedPrefixBoundary(events) {
  let lastTurnEnd = -1;
  for (let i = events.length - 1; i >= 0; i--)
    if (events[i].type === "turn/end") { lastTurnEnd = i; break; }
  if (lastTurnEnd < 0) return undefined;
  let boundary = events[lastTurnEnd].seq;
  for (const next of events.slice(boundary + 1)) {
    if (next.type === "turn/start"
     || (next.type === "user/message" && next.surfaceOp === "append")
     || next.type === "agent/inbox/spliced") break;
    boundary = next.seq;
  }
  return boundary;
}

const ser = (msgs) => JSON.stringify(msgs);
/** SurfaceFoldResult 没有 .messages —— 要用 nodes + projectedMessages 取 */
const msgsOf = (events) => {
  const r = foldSurface(events);
  const bySeq = new Map(events.map((e) => [e.seq, e]));
  return r.nodes
    .map((seq) => deriveEventMessage(bySeq.get(seq), r.projectedMessages))
    .filter(Boolean);
};

// ═══ 主流程 ═══
console.log("\n══ ① fixture 先过 validateSessionLog（形状不合规则后面全不可信）══");
const fx = buildFixture();
check("seq 从 0 连续", fx.every((e, i) => e.seq === i), JSON.stringify(fx.map(e => e.seq)));
check("callId 三处对齐",
  fx.find(e => e.type === "assistant/message" && e.seq === 9)
     .data.message.content.some(b => b.type === "tool-call" && b.id === "call-1")
  && fx.find(e => e.type === "tool/call").data.callId === "call-1"
  && fx.find(e => e.type === "tool/result").data.message.toolCallId === "call-1");
const HEADER = { version: 4, id: "session-test-0001", createdAt: 1700000000000,
                 isSeeded: false, cwd: "/tmp" };
try {
  validateSessionLog(HEADER, fx);
  check("validateSessionLog 通过", true);
} catch (e) {
  check("validateSessionLog 通过", false, String(e.message).slice(0, 300));
}

console.log("\n══ ② turn→seq 映射：3 轮，fork 在 T2 的 turn/end ══");
const B2 = 14;   // T2 的 turn/end
const B3 = 20;   // T3 的 turn/end
check("latestCompletedPrefixBoundary(全量) === T3 turn/end",
  latestCompletedPrefixBoundary(fx) === B3,
  `got ${latestCompletedPrefixBoundary(fx)} want ${B3}`);
check("不传 atSeq = 复制当前（证据：边界在最后一个 turn/end）",
  fx[latestCompletedPrefixBoundary(fx)].type === "turn/end");

console.log("\n══ ③ 正例：fork 在 turn/end（B2=14）══");
const child = buildForkSeed(fx, B2);
// 3a 逐事件比对
const prefix = fx.slice(0, B2 + 1);
const sameEvents = prefix.every((e, i) => {
  const c = child[i];
  return c.type === e.type && c.seq === e.seq
      && JSON.stringify(c.data) === JSON.stringify(e.data);
});
check("child[0..B2] 与父前缀逐事件相同（type/seq/data）", sameEvents);
check("at 是闭区间：seq 14（turn/end）在 child 里", child.some(e => e.seq === 14 && e.type === "turn/end"));
check("末尾只多一个 session/end-seed",
  child.length === prefix.length + 1
  && child[child.length - 1].type === "session/end-seed"
  && child[child.length - 1].data.inherited === true,
  `child=${child.length} prefix=${prefix.length} last=${child.at(-1)?.type}`);
check("turn-end 边界 → 零合成 closers（repair.ts:83 openTurn===null → return []）",
  openTurnClosers(prefix, { kind: "forked" }).length === 0);
check("无合成 tool/result", !child.slice(prefix.length).some(e => e.type === "tool/result"));
// 3b foldSurface 比对
const msgsParent = msgsOf(prefix);
const msgsChild = msgsOf(child);
check("foldSurface(子) === foldSurface(父前缀) 逐字节一致",
  ser(msgsParent) === ser(msgsChild),
  `parent=${ser(msgsParent).length} child=${ser(msgsChild).length}`);
// 3c 标记：含 T1/T2、不含 T3
const t = ser(msgsChild);
check("子含 MARKER-T1 与 MARKER-T2", t.includes("MARKER-T1") && t.includes("MARKER-T2"));
check("子不含 MARKER-T3", !t.includes("MARKER-T3"));
check("子含 tool 结果 TOOL-OK（配对完好）", t.includes("TOOL-OK"));

console.log("\n══ ④ 反例：切在 tool/call(10) ↔ tool/result(11) 之间 ══");
const Bm = 10;
const childM = buildForkSeed(fx, Bm);
const closers = openTurnClosers(fx.slice(0, Bm + 1), { kind: "forked" });
check("mid-turn 会合成 closers", closers.length > 0, `got ${closers.length}`);
check("合成出 tool/result（会进 messages！）", closers.some(e => e.type === "tool/result"),
  JSON.stringify(closers.map(e => e.type)));
check("合成出 step/end + turn/end",
  closers.some(e => e.type === "step/end") && closers.some(e => e.type === "turn/end"));
const mParent = ser(msgsOf(fx.slice(0, Bm + 1)));
const mChild = ser(msgsOf(childM));
check("⚠ 反例：mid-turn 的子 messages ≠ 父前缀（prompt 被改变）",
  mParent !== mChild,
  `parent=${mParent.length} child=${mChild.length}`);
// 合成的 tool/result 内容不是原文 TOOL-OK（ToolCallRecovery 自己造一条），
// 所以断言改为「多出的正是那一条 tool 角色消息」——这才是反例的实质。
const listP = msgsOf(fx.slice(0, Bm + 1));
const listC = msgsOf(childM);
check("反例：child 比父前缀多 1 条（合成的 tool/result）",
  listC.length === listP.length + 1,
  `parent=${listP.length} child=${listC.length}`);
check("多出的那条是 tool 角色",
  listC[listC.length - 1]?.role === "tool",
  JSON.stringify(listC.at(-1)?.role));
check("反例：prompt 确实被改变（条数不同 → 不是同一份 payload）",
  ser(listC) !== ser(listP));

console.log(`\n${fails === 0 ? "✅" : "❌"} ${oks} 通过 / ${fails} 失败`);
process.exit(fails === 0 ? 0 : 1);
