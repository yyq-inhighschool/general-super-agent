/**
 * GSA 出口治理插件 · 验收脚本（不花钱，全部本地）
 *
 *   node dsh-plugin/verify.mjs
 *
 * 覆盖 6 条验收：
 *   1. 构造 GsaAdapter 后 adapter.resolveModel(ROUTE, 'mimo-v2.6-flash') 不抛
 *   2. adapter.listModels(ROUTE) 返回模型列表，不抛「环境变量未设置」
 *   3. adapter.providerInfo / providerRetryPolicy 正常
 *   4. mock ctx 跑 apply()：registerAdapter 恰好一次，gsaCfg 正确
 *   5. gsaTransform 的 7 条单测（由外层跑 `node dsh-plugin/test.mjs`）
 *   6. 不改 DSH 任何文件（本脚本只读 /opt/dshapp/runtime 与 $DSH_HOME）
 *   7. 额外：请求真的派发到端点（fetch 打桩，不出网、不花钱）
 *
 * 第 2 条用**真实的** `LocalCredentialProvider` 读真实的
 * `/root/projects/.dsh/.credentials.yaml` —— 不是替身、不是 env。
 * key 的值全程不打印、不进断言文案。
 */
// 依赖在 **DSH 运行时**里（@deepseek-ai/*），仓库本身不带 ——
// 干净克隆下会 ERR_MODULE_NOT_FOUND。原先是静态 import，直接崩栈，
// 看起来像脚本坏了；实际只是「这个环境没有 DSH 运行时」。
// 改为动态加载：缺依赖 → 打明确的 SKIP 并 exit 0，不冒充通过也不冒充失败。
let apply, createGsaAdapter, ROUTE, resolvedProfiles, Context, Service, LocalCredentialProvider;
try {
  ({ default: apply, createGsaAdapter, ROUTE, resolvedProfiles } = await import("./index.js"));
  ({ Context, Service } = await import("@deepseek-ai/cordis"));
  ({ LocalCredentialProvider } = await import("@deepseek-ai/dsh-credentials-local"));
} catch (e) {
  if (e && (e.code === "ERR_MODULE_NOT_FOUND" || /Cannot find package/.test(String(e.message)))) {
    const missing = String(e.message).match(/Cannot find package '([^']+)'/);
    console.log("SKIP: 需要 DSH 运行时依赖"
      + (missing ? `（缺 ${missing[1]}）` : "")
      + " —— 本仓库不带 @deepseek-ai/*，干净克隆里跑不了。");
    console.log("      这不是失败：在装有 DSH 的机器上（或工作区）再跑一次即可。");
    process.exit(0);
  }
  throw e;
}

const CRED_REF = "XIAOMI_TOKEN_PLAN_CN_API_KEY";
const CRED_FILE = "/root/projects/.dsh/.credentials.yaml";
const MODEL = "mimo-v2.6-flash";
const GSA_CFG = { thresholdTokens: 6000, keepRecent: 24, enabled: true };

let pass = 0;
let fail = 0;
const t = async (name, fn) => {
  try {
    await fn();
    console.log("  PASS " + name);
    pass += 1;
  } catch (error) {
    console.log("  FAIL " + name + " — " + (error && error.message));
    fail += 1;
  }
};
const eq = (got, want, what) => {
  if (got !== want) throw new Error(`${what}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`);
};

// ── 真实凭据 seam ────────────────────────────────────────────────
const credCtx = new Context();
const credentials = new LocalCredentialProvider(credCtx, { path: CRED_FILE, watch: false });
const init = credentials[Service.init]();
const disposers = [];
for (let step = await init.next(); !step.done; step = await init.next()) {
  if (typeof step.value === "function") disposers.push(step.value);
}

/** 只提供 seam 的最小 ctx：`get` 是 DSH 官方口径的 optional service 取法。 */
function mockCtx({ withCredentials = true, llm } = {}) {
  const services = {};
  if (withCredentials) services.credentials = credentials;
  if (llm !== undefined) services.llm = llm;
  const effects = [];
  return {
    effects,
    get: (name) => services[name],
    effect: (fn) => {
      effects.push(fn);
      return () => {};
    },
    logger: { info() {}, warn() {}, error() {}, debug() {} },
  };
}

console.log("\n== Bug 1 前置：profile 形状（官方 resolveProfiles 产出）==");
const profile = resolvedProfiles.get(ROUTE);
console.log("  modelErrors 是 Map :", profile?.modelErrors instanceof Map, "（空 =", [...profile.modelErrors.keys()].length, "项）");
console.log("  configuredMaxTokens :", [...profile.configuredMaxTokens.entries()]);
console.log("  piProvider          :", profile?.piProvider?.id, "→", profile?.piProvider?.getModels().map((m) => m.id).join(","));
console.log("  retryPolicy         :", JSON.stringify(profile?.retryPolicy));
console.log("  apiKeyEnv           :", JSON.stringify(profile?.apiKeyEnv), "(ref 名，不是值)");
console.log("  env 里有这个变量吗  :", process.env[CRED_REF] !== undefined, "（旧版就是读它，所以必炸）");

await t("1. resolveModel(ROUTE, model) 不抛", async () => {
  const adapter = createGsaAdapter(mockCtx(), GSA_CFG);
  const info = await adapter.resolveModel(ROUTE, MODEL);
  eq(info.provider, ROUTE, "provider");
  eq(info.id, MODEL, "id");
  eq(info.context.contextWindow, 1048576, "contextWindow");
  console.log("       →", info.name, "| ctx", info.context.contextWindow, "| defaultMaxTokens", info.defaultMaxTokens);
});

await t("2. listModels(ROUTE) 返回模型列表（不抛「环境变量未设置」）", async () => {
  const adapter = createGsaAdapter(mockCtx(), GSA_CFG);
  const models = await adapter.listModels(ROUTE);
  eq(models.length, 1, "模型数");
  eq(models[0].id, MODEL, "模型 id");
  eq(models[0].inputModalities.join("+"), "text+image", "输入模态");
  console.log("       →", JSON.stringify(models));
});

await t("2b. 没有凭据 seam 且 env 未设 → 按 seam 契约回 []（MISSING_CREDENTIAL）", async () => {
  const adapter = createGsaAdapter(mockCtx({ withCredentials: false }), GSA_CFG);
  const models = await adapter.listModels(ROUTE);
  eq(models.length, 0, "应返回空列表而不是抛错");
});

await t("3. providerInfo / providerRetryPolicy 正常", async () => {
  const adapter = createGsaAdapter(mockCtx(), GSA_CFG);
  const info = adapter.providerInfo(ROUTE);
  eq(info.id, ROUTE, "id");
  eq(info.name, "GSA MiMo (xiaomi-token-plan-cn)", "displayName");
  const retry = adapter.providerRetryPolicy(ROUTE);
  if (retry === undefined || typeof retry !== "object") throw new Error("retryPolicy 应是对象");
  console.log("       →", JSON.stringify(info), "| retry", JSON.stringify(retry));
});

await t("4. mock ctx 跑 apply()：registerAdapter 一次，gsaCfg 正确", async () => {
  const saved = {
    threshold: process.env.GSA_THRESHOLD,
    keep: process.env.GSA_KEEP_RECENT,
    enabled: process.env.GSA_ENABLED,
  };
  process.env.GSA_THRESHOLD = "7000";
  process.env.GSA_KEEP_RECENT = "6";
  process.env.GSA_ENABLED = "0";
  try {
    let calls = 0;
    let seenRoutes;
    let seenAdapter;
    const ctx = mockCtx({
      llm: {
        registerAdapter(routes, adapter) {
          calls += 1;
          seenRoutes = routes;
          seenAdapter = adapter;
          return () => {};
        },
      },
    });
    apply(ctx);
    eq(calls, 1, "registerAdapter 调用次数");
    eq(JSON.stringify(seenRoutes), JSON.stringify([ROUTE]), "注册的路由");
    eq(ctx.effects.length, 1, "ctx.effect 调用次数");
    if (typeof ctx.effects[0] !== "function") throw new Error("ctx.effect 应收到一个函数");
    const cfg = seenAdapter.gsaCfg;
    eq(cfg.thresholdTokens, 7000, "thresholdTokens");
    eq(cfg.keepRecent, 6, "keepRecent");
    eq(cfg.enabled, false, "enabled");
    console.log("       → routes", JSON.stringify(seenRoutes), "| gsaCfg", JSON.stringify(cfg));
  } finally {
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  }
});

await t("7. 请求真的派发到端点（fetch 打桩，0 网络 0 花费）", async () => {
  const adapter = createGsaAdapter(mockCtx(), GSA_CFG);
  const calls = [];
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (input, init = {}) => {
    const url = typeof input === "string" ? input : input.url;
    const headers = init.headers instanceof Headers ? Object.fromEntries(init.headers) : (init.headers ?? {});
    calls.push({
      url,
      method: init.method ?? "GET",
      authorization: Object.keys(headers).some((k) => k.toLowerCase() === "authorization"),
    });
    return new Response(JSON.stringify({ error: { message: "stub" } }), {
      status: 500,
      headers: { "content-type": "application/json" },
    });
  };
  try {
    const prepared = await adapter.prepareCall(ROUTE, MODEL);
    try {
      for await (const _ of prepared.stream({
        provider: ROUTE,
        model: MODEL,
        messages: [{ role: "user", content: [{ type: "text", text: "hi" }] }],
      })) {
        /* 上游被打桩，收不到任何 chunk */
      }
    } catch {
      /* 500 → pi-ai 报错是预期的；我们只要"请求已经发出去"这个事实 */
    }
  } finally {
    globalThis.fetch = realFetch;
  }
  eq(calls.length, 1, "出站请求数");
  eq(calls[0].method, "POST", "HTTP 方法");
  eq(calls[0].url, "https://token-plan-cn.xiaomimimo.com/v1/chat/completions", "端点");
  if (!calls[0].authorization) throw new Error("请求没带 Authorization");
  if (JSON.stringify(calls).includes("tp-ck")) throw new Error("key 泄漏到输出");
  console.log("       →", JSON.stringify(calls));
});

for (const disposer of disposers) await disposer();

console.log(`\n  ${pass}/${pass + fail} 通过\n`);
process.exit(fail ? 1 : 0);
