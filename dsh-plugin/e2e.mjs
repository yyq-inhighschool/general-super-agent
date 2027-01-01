/**
 * 端到端验收：构造 adapter → 走 stream() → **真实 HTTP** → 看 transform 是否生效。
 *
 * 跑法（需要 MiMo key，约 300 tokens ≈ ¥0.0001）：
 *   OPENAI_API_KEY=$(cat /tmp/.mimo) \
 *   OPENAI_BASE_URL=https://token-plan-cn.xiaomimimo.com/v1 \
 *   node e2e.mjs
 *
 * 判据：
 *   · inputTokens 应明显小于"变换前"的估算（折叠生效）
 *   · 模型回复应体现收到了 [GSA 懒注入] 指针
 *   · 全程不打印 key
 *
 * 2027-01-01 首次真跑：变换前 1430t → 实发 244t；模型复述了指针指令。
 */
import { createGsaAdapter, ROUTE } from "./index.js";
import { estMessages } from "./gsaTransform.js";
import { Context, Service } from "@deepseek-ai/cordis";
import { LocalCredentialProvider } from "@deepseek-ai/dsh-credentials-local";

const MODEL = "mimo-v2.6-flash";
const credCtx = new Context();
const credentials = new LocalCredentialProvider(credCtx, {
  path: "/root/projects/.dsh/.credentials.yaml", watch: false });
const init = credentials[Service.init]();
for (let s = await init.next(); !s.done; s = await init.next()) { /* drain */ }

const ctx = { get: (n) => (n === "credentials" ? credentials : undefined), logger: console };
const adapter = createGsaAdapter(ctx, { thresholdTokens: 300, keepRecent: 4, enabled: true });

const block = (t) => [{ type: "text", text: t }];
const body = (i) => `第${i}条：这是一段用来触发折叠的较长内容，填充填充填充填充填充填充填充填充填充。`;
const msgs = Array.from({length:60},(_,i)=> i%2
  ? { role:"assistant", source:{kind:"model",provider:"mock",model:"mock"}, content: block(body(i)) }
  : { role:"user", content: block(body(i)) });

console.log("① resolveModel :", (await adapter.resolveModel(ROUTE, MODEL)).name);
console.log("② listModels   :", (await adapter.listModels(ROUTE)).map(m=>m.id).join(", "));
console.log("③ 变换前       :", estMessages(msgs), "tokens /", msgs.length, "条");

const chunks=[]; let usage=null; let err=null;
try {
  for await (const c of adapter.stream({ provider: ROUTE, model: MODEL, messages: msgs,
      system: "你是一个简短回答的助手。", maxTokens: 64 })) {
    if (c.type==="text-delta") chunks.push(c.text);
    if (c.type==="usage") usage=c.usage;
    if (c.type==="finish") console.log("④ finish       :", JSON.stringify(c.reason));
  }
} catch(e){ err=e; console.log("   STACK:", (e.stack||"").split("\n").slice(0,6).join("\n         ")); }
if (err) { console.log("❌ 出错:", err.code||"", String(err.message).slice(0,200)); process.exit(1); }
console.log("⑤ 模型回复     :", (chunks.join("")||"(空)").slice(0,200));
console.log("⑥ usage        :", JSON.stringify(usage));
if (usage && usage.inputTokens < estMessages(msgs)) console.log("✅ 折叠生效：", estMessages(msgs), "→", usage.inputTokens, "inputTokens");
else console.log("⚠️ 折叠未见效果");
