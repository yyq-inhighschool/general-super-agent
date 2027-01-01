/**
 * ═══════════════════════════════════════════════════════════════
 * GSA 出口治理插件 · @local/gsa-egress
 * ═══════════════════════════════════════════════════════════════
 *
 * 【一句话】注册一个 gsa-* provider 路由，继承 PiAiAdapter，
 *           在 stream() 里对 payload 做折叠与懒注入，**协议层 0 行**。
 *
 * 【为什么必须走这条路】（2027-01-01 重扫 17 个 waterfall 的结论）
 *   agent/pre-step   → 只给 UserMessage[]（改不了 system / assistant / tool）
 *   llm/stream       → LOOP 请求 deep-frozen，文档写死 "read it, never rewrite it"，
 *                      且 next() 是无参闭包，塞不进新 payload
 *   agent/request    → 只有 {turn,step,signal}，改 provider/model 直接 throw
 *   system-prompt/*  → 只管 presentation，规矩禁改文本
 *   prepareCall      → 只有 4 个采样标量
 *   wrap/decorate    → 一个都没有
 *   ⇒ **唯一的口是 LlmAdapter.stream()**
 *
 * 【协议层为什么是 0 行】
 *   继承 PiAiAdapter：SSE 流式、重试、工具块、图片、错误码、DSH↔pi-ai 映射
 *   全部继承。本文件只写 transform 的调用。
 *
 * 【已知边界 —— 留给人类，不在这版解决】
 *   B1 MVP 的 profiles 是**硬编码**（指向与 xiaomi-token-plan-cn 同端点），
 *      没接 Config 服务。正式版应从 cordis.patch.yml 的 providers 读。
 *   B2 auth 是**桩**（`{credentials:{},authContext:{}}`）——
 *      apiKeyEnv 路由不走 OAuth 登录所以能跑；**OAuth 路由不可用**。
 *   B3 折叠只在"段内无 tool 角色"时生效（gsaTransform R1）。
 *   B4 冷日志 recall 没接 —— 折叠后细节取不回，只能靠模型"答未随附"。
 */
import { PiAiAdapter } from "@deepseek-ai/dsh-llm-pi-ai";
import { gsaTransform } from "./gsaTransform.js";

const ROUTE = "gsa-xiaomi-token-plan-cn";

/** 硬编码 profile（B1）：与 cordis.patch.yml 里 xiaomi-token-plan-cn 同端点同模型 */
function buildProfile() {
  return {
    provider: ROUTE,
    displayName: "GSA MiMo (xiaomi-token-plan-cn)",
    api: "openai-completions",
    baseURL: "https://token-plan-cn.xiaomimimo.com/v1",
    apiKeyEnv: "XIAOMI_TOKEN_PLAN_CN_API_KEY",
    models: [
      {
        id: "mimo-v2.6-flash",
        name: "MiMo-V2.6-Flash",
        contextWindow: 1048576,
        maxTokens: 131072,
        input: ["text", "image"],
      },
    ],
    // ResolvedPiAiProviderProfile 要求这些字段（"after defaulting" 意味着要自己给）
    streamIdleTimeoutMs: 30000,
    maxRequestImageBytes: 20 * 1024 * 1024,
    maxRequestImages: 20,
    imageOffloadCountQuantum: 5,
    requestImageBudgetCount: 20,
    requestImagePixelBudget: 4194304,
  };
}

/** 继承 PiAiAdapter，只重写 stream —— 抽象类其余方法全部继承 */
class GsaAdapter extends PiAiAdapter {
  constructor(opts, gsaCfg) {
    super(opts);
    this.gsaCfg = gsaCfg;
  }

  async *stream(options) {
    // ★ 这就是 GSA 的出口：换一个 payload 对象，原 options 一个字节不动
    const next = gsaTransform(options, this.gsaCfg);
    yield* super.stream(next);
  }
}

export default function apply(ctx) {
  const profile = buildProfile();
  const profiles = new Map([[ROUTE, profile]]);

  const adapter = new GsaAdapter(
    {
      profiles: () => profiles,
      resolveApiKey: async (_provider, prof) => {
        const ref = prof?.apiKeyEnv ?? "XIAOMI_TOKEN_PLAN_CN_API_KEY";
        const v = process.env[ref];
        if (!v) throw new Error(`gsa-egress: 环境变量 ${ref} 未设置`);
        return v;
      },
      // 桩：apiKeyEnv 路由不走 OAuth（见 B2）
      auth: { credentials: {}, authContext: {} },
    },
    {
      // gsaTransform 的配置（对应 harness 的 --card-mode / cap）
      thresholdTokens: Number(process.env.GSA_THRESHOLD ?? 6000),
      keepRecent: Number(process.env.GSA_KEEP_RECENT ?? 24),
      enabled: process.env.GSA_ENABLED !== "0",
    },
  );

  // 用 ctx.get('llm') 而不是 ctx.llm —— 后者要求在 cordis 里声明 inject: ['llm']，
  // 本插件的 cordis.patch.yml 只注册 Loader 条目、不发布 service，声明不了注入。
  // （DSH 官方口径：optional 用 ctx.get(...)，hardDependency 才用 ctx.xxx）
  const llm = typeof ctx.get === "function" ? ctx.get("llm") : undefined;
  if (!llm || typeof llm.registerAdapter !== "function") {
    ctx.logger?.warn?.("gsa-egress: ctx.llm 不可用，跳过路由注册");
    return;
  }
  const handle = llm.registerAdapter([ROUTE], adapter);
  ctx.effect(() => handle());

  ctx.logger?.info?.(
    `gsa-egress: registered route "${ROUTE}" ` +
      `(threshold=${process.env.GSA_THRESHOLD ?? 6000}, keep=${process.env.GSA_KEEP_RECENT ?? 24}, ` +
      `enabled=${process.env.GSA_ENABLED !== "0"})`,
  );
}
