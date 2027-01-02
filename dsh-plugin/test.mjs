import { gsaTransform, est, estMessages } from "./gsaTransform.js";

let pass = 0, fail = 0;
const t = (name, fn) => {
  try { fn(); console.log("  PASS " + name); pass++; }
  catch (e) { console.log("  FAIL " + name + " — " + e.message); fail++; }
};
const eq = (a, b, m) => { if (a !== b) throw new Error(`${m}: got ${a}, want ${b}`); };
const ok = (c, m) => { if (!c) throw new Error(m); };

const mk = (n, role = "user") =>
  Array.from({ length: n }, (_, i) => ({ role, content: `消息 ${i} `.repeat(20) }));

/** 真实 agent 会话形态：block 数组 content + 完整 assistant(tool_calls) ↔ tool(result) 配对 */
const block = (s) => [{ type: "text", text: s }];
const pad = (i) => `第${i}条：这是一段足够长的历史内容，用来触发折叠并检验工具配对边界。`;
const txt = (role, i) => ({ role, content: block(`${pad(i)} `.repeat(3)) });
const call = (i, id) => ({
  role: "assistant",
  content: block(`${pad(i)} `.repeat(3)),
  toolCalls: [{ id, function: { name: "run", arguments: "{}" } }],
});
const result = (id, i) => ({
  role: "tool",
  toolCallId: id,
  content: block(`工具 ${id} 的返回结果：${pad(i)} `.repeat(3)),
});

/** 生成 n 组「文本回合 + 工具配对」的真实形态会话 */
function realSession(n) {
  const msgs = [];
  for (let i = 0; i < n; i++) {
    const id = `c${i}`;
    msgs.push(txt("user", i * 4));
    msgs.push(call(i * 4 + 1, id));
    msgs.push(result(id, i * 4 + 2));
    msgs.push(txt("assistant", i * 4 + 3));
  }
  return msgs;
}

/** 断言输出内 tool_call_id 与 tool.result 双向一一对应，无孤儿 */
function assertNoOrphans(msgs, where) {
  const calls = new Map(), results = new Map();
  for (const m of msgs) {
    for (const tc of m.toolCalls || []) calls.set(tc.id, (calls.get(tc.id) || 0) + 1);
    if (m.role === "tool") results.set(m.toolCallId, (results.get(m.toolCallId) || 0) + 1);
  }
  for (const [id, n] of calls) eq(results.get(id) || 0, n, `${where}: call ${id} 缺结果`);
  for (const [id, n] of results) eq(calls.get(id) || 0, n, `${where}: 孤儿 tool 结果 ${id}`);
}
const foldedOf = (out) => out.messages.find((m) => m.content &&
  (typeof m.content === "string" ? m.content : m.content[0]?.text || "").includes("GSA 折叠"));
const textOf = (m) => typeof m.content === "string" ? m.content : m.content.map((b) => b.text || "").join("");

t("小输入返回原对象（零开销）", () => {
  const o = { messages: mk(3) };
  eq(gsaTransform(o, { thresholdTokens: 6000 }), o, "应是同一引用");
});

t("disabled=true 返回原对象（§9 关闭）", () => {
  const o = { messages: mk(500) };
  eq(gsaTransform(o, { enabled: false }), o, "应是同一引用");
});

t("超阈值会折叠，且最近 keepRecent 条保留（纯文本兼容）", () => {
  const msgs = mk(100);
  const out = gsaTransform({ messages: msgs }, { thresholdTokens: 100, keepRecent: 24 });
  eq(out.messages.length, 26, "1 折叠 + 24 保留 + 1 指针");
  eq(out.messages[0].content.includes("GSA 折叠"), true, "首条应是折叠说明");
  eq(out.messages[out.messages.length - 1].content.includes("GSA 懒注入"), true, "末条应是懒注入指针");
});

t("含真实 tool 角色的旧段 → 折叠生效且无孤儿（替代旧 R1 负例）", () => {
  const msgs = realSession(20); // 80 条，其中 20 条 tool（25%）
  const out = gsaTransform({ messages: msgs }, { thresholdTokens: 100, keepRecent: 12 });
  const f = foldedOf(out);
  ok(f, "含完整配对时应折叠");
  const kept = out.messages.slice(1, out.messages.length - 1);
  assertNoOrphans(kept, "保留段");
  ok(out.messages.length < msgs.length, "应显著缩短");
});

t("配对跨越原 rawCut → 整组移到同一侧，不拆散", () => {
  const msgs = realSession(15);
  const cut = msgs.length - 12; // 60 - 12 = 48，恰好落在某组中间
  // 在 cut-1 放 assistant(tool_calls)、cut 放对应结果，制造跨界配对
  msgs[cut - 1] = call(999, "cross-1");
  msgs[cut] = result("cross-1", 1000);
  const out = gsaTransform({ messages: msgs }, { thresholdTokens: 100, keepRecent: 12 });
  const f = foldedOf(out);
  ok(f, "跨界配对应通过对齐后仍折叠");
  const kept = out.messages.slice(1, out.messages.length - 1);
  assertNoOrphans(kept, "保留段");
  ok(kept.some((m) => m.toolCallId === "cross-1"), "完整配对应落在同一侧");
});

t("护栏 1：折叠说明跨两轮字节完全相同、不含动态数字", () => {
  const cfg = { thresholdTokens: 100, keepRecent: 8 };
  const a = foldedOf(gsaTransform({ messages: realSession(15) }, cfg));
  const b = foldedOf(gsaTransform({ messages: realSession(30) }, cfg));
  ok(a && b, "两轮都应折叠");
  eq(textOf(b), textOf(a), "折叠说明跨轮字节不同（会打穿缓存）");
  eq(/\d/.test(textOf(a)), false, "折叠说明不应含数字");
  ok(textOf(a).includes("请重跑该操作"), "应告诉模型工具结果已折叠、怎么补");
});

t("锚点不落进冻结前缀 A：A 原样在前，折叠说明紧跟其后", () => {
  const msgs = realSession(20);
  const frozen = msgs.slice(0, 5);
  const out = gsaTransform({ messages: msgs },
    { thresholdTokens: 100, keepRecent: 12, frozenPrefixCount: 5 });
  const f = foldedOf(out);
  ok(f, "A 之后仍应折叠");
  eq(JSON.stringify(out.messages.slice(0, 5)), JSON.stringify(frozen), "A 被改动");
  eq(out.messages[5], f, "折叠说明应锚在 A 之后第一条");
  assertNoOrphans(out.messages.slice(6, out.messages.length - 1), "保留段");
});

t("frozenPrefixCount 覆盖切点 → 放弃折叠", () => {
  const msgs = realSession(6); // 24 条，rawCut = 24 - 12 = 12
  const out = gsaTransform({ messages: msgs },
    { thresholdTokens: 100, keepRecent: 12, frozenPrefixCount: 12 });
  eq(foldedOf(out), undefined, "不该折叠");
});

t("省不下足够 token → 放弃折叠", () => {
  const msgs = realSession(12);
  const out = gsaTransform({ messages: msgs },
    { thresholdTokens: 100, keepRecent: 40, minSavingTokens: 1e9 });
  eq(foldedOf(out), undefined, "省不下应放弃");
});

t("孤儿 tool 结果 → 双向校验挡住折叠（保守）", () => {
  const msgs = realSession(20);
  msgs[5] = result("orphan-no-call", 555); // 没有对应 assistant(tool_calls)
  const out = gsaTransform({ messages: msgs }, { thresholdTokens: 100, keepRecent: 12 });
  eq(foldedOf(out), undefined, "有孤儿不该折叠");
});

t("不原地修改输入（deep-frozen 安全）", () => {
  const msgs = mk(80);
  const frozen = Object.freeze({ messages: Object.freeze(msgs.slice()) });
  const before = JSON.stringify(frozen.messages[0]);
  gsaTransform(frozen, { thresholdTokens: 100, keepRecent: 10 });
  eq(JSON.stringify(frozen.messages[0]), before, "输入被改了");
});

t("est 与 harness 口径一致（1字≈0.6t）", () => {
  eq(est("abcdefghij"), 6, "10 字符 × 0.6 = 6");
  eq(est(""), 0, "空串 0");
});

t("estMessages 对 block 数组也计数", () => {
  const n = estMessages([{ role: "assistant", content: [{ type: "text", text: "hello" }] }]);
  eq(n > 0, true, "应算出非零");
});

console.log(`\n  ${pass}/${pass + fail} 通过`);
process.exit(fail ? 1 : 0);
