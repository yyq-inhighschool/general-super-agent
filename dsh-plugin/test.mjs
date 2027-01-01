import { gsaTransform, est, estMessages } from "./gsaTransform.js";

let pass = 0, fail = 0;
const t = (name, fn) => {
  try { fn(); console.log("  PASS " + name); pass++; }
  catch (e) { console.log("  FAIL " + name + " — " + e.message); fail++; }
};
const eq = (a, b, m) => { if (a !== b) throw new Error(`${m}: got ${a}, want ${b}`); };

const mk = (n, role = "user") =>
  Array.from({ length: n }, (_, i) => ({ role, content: `消息 ${i} `.repeat(20) }));

t("小输入返回原对象（零开销）", () => {
  const o = { messages: mk(3) };
  eq(gsaTransform(o, { thresholdTokens: 6000 }), o, "应是同一引用");
});

t("disabled=true 返回原对象（§9 关闭）", () => {
  const o = { messages: mk(500) };
  eq(gsaTransform(o, { enabled: false }), o, "应是同一引用");
});

t("超阈值会折叠，且最近 keepRecent 条保留", () => {
  const msgs = mk(100);
  const out = gsaTransform({ messages: msgs }, { thresholdTokens: 100, keepRecent: 24 });
  eq(out.messages.length, 26, "1 折叠 + 24 保留 + 1 指针");
  eq(out.messages[0].content.includes("GSA 折叠"), true, "首条应是折叠说明");
  eq(out.messages[out.messages.length - 1].content.includes("GSA 懒注入"), true, "末条应是懒注入指针");
});

t("折叠段含 tool 角色 → 放弃折叠（R1）", () => {
  const msgs = mk(60);
  msgs[3] = { role: "tool", content: "结果" };
  const out = gsaTransform({ messages: msgs }, { thresholdTokens: 100, keepRecent: 10 });
  eq(out.messages.some((m) => m.content.includes("GSA 折叠")), false, "不该有折叠说明");
  eq(out.messages.length > 60, true, "应保留原条数（只加指针）");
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
