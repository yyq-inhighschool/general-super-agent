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
 * ───────────────────────────────────────────────────────────────
 * 【2027-01-01 修：手搓 profile 会本地必崩，改成用官方 resolveProfiles】
 * ───────────────────────────────────────────────────────────────
 *
 * Bug 1 —— `PiAiAdapter.modelOf`（lib/index.js:2203）第一行就是
 *   ```js
 *   const failure = profile.modelErrors.get(model) ?? (profile.piProvider === void 0 ? … : …)
 *   ```
 *   旧版 `buildProfile()` 手写了一个"看起来像"的扁平对象，没有
 *   `modelErrors` / `configuredMaxTokens` 两个 Map，也没有 `retryPolicy`
 *   默认值 ⇒ `TypeError: Cannot read properties of undefined (reading 'get')`，
 *   `resolveModel` / `prepareCall` 全部复现，请求根本发不出去。
 *   更要命的是 `profile.piProvider` 缺失：`current()` 里
 *   `if (profile.piProvider !== undefined) models.setProvider(...)` 直接跳过，
 *   集合里一个模型都没有 ⇒ `getModel` 必 undefined ⇒ `UNKNOWN_MODEL`。
 *
 *   **修法**：不再自己拼，改用包官方的
 *   `resolveProfiles({ [route]: spec }, 'deferred')`
 *   （`src/config.ts:495`，编译进 lib 但未导出）。包的 exports map 写死了
 *   `"./src/*": "./src/*"`，等于官方把这条路敞开；Node 不给 node_modules 下的
 *   `.ts` 剥类型，`tsLoader.js` 的 `registerHooks` 补上这一步。
 *   于是 profile 的每个字段 —— `modelErrors`、`configuredMaxTokens`、
 *   `retryPolicy`、图片预算、`streamIdleTimeoutMs`、`piProvider` —— 都由官方
 *   默认逻辑产出，和 `llm-pi-ai` 那条链一模一样。
 *
 * Bug 2 —— 旧版 `resolveApiKey` 读 `process.env.XIAOMI_TOKEN_PLAN_CN_API_KEY`，
 *   但 host 进程 environ 里根本没有这个变量；真 key 存在 DSH 凭据库
 *   （`$DSH_HOME/.credentials.yaml` 的 `refs:` 段）。于是 `listModels` 抛
 *   「环境变量未设置」。
 *
 *   **修法**：走官方凭据 seam —— `resolveCredentialRef(ctx, credentialRef(ref))`
 *   （`@deepseek-ai/dsh-credentials` 导出），它先问 `ctx.get('credentials')`，
 *   没有 service 才回落 launch environment。命中失败时抛官方的
 *   `LlmError(..., 'MISSING_CREDENTIAL')`，这样 `listModels` 按 seam 契约
 *   返回 `[]` 而不是把异常甩给调用方。**key 从不进日志、从不进错误文案。**
 *
 * 【已知边界 —— 留给人类，不在这版解决】
 *   B1 MVP 的 profile 仍是硬编码 spec（指向与 xiaomi-token-plan-cn 同端点），
 *      没接 Config 服务；正式版应从 cordis.patch.yml 的 providers 读。
 *   B2 OAuth 登录流（`registerPiAiFlows`）没接 —— 本插件不注册 login 流程，
 *      apiKeyEnv 路由不受影响。
 *   B3 折叠按完整 tool 配对边界切、双向校验无孤儿（gsaTransform R1）；
 *      折叠说明固定文案且锚点不落进冻结前缀 A，避免打穿 warm cache（R3）。
 *   B4 冷日志 recall 没接 —— 折叠后细节取不回，只能靠模型重跑或"答未随附"。
 */
import { PiAiAdapter } from "@deepseek-ai/dsh-llm-pi-ai";
import { LlmError, resolveImageAttachmentAccess } from "@deepseek-ai/dsh-llm";
import { credentialRef, resolveCredentialRef } from "@deepseek-ai/dsh-credentials";
import { registerTsLoader } from "./tsLoader.js";
import { gsaTransform } from "./gsaTransform.js";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { defineTool } from "@deepseek-ai/dsh-tools";
import { gsaFork } from "./gsaFork.js";

/**
 * 显式开关的持久状态（§9.1「点就生效」的最小实现）。
 *
 * 放在插件目录**之外** —— pnpm 会把包复制进 node_modules，包内写入下次安装即被覆盖。
 * 路径可用 GSA_STATE_FILE 覆盖；默认 ~/.gsa-egress.json。
 *
 * 语义：**下一轮生效**（stream() 每轮读一次，改完不用重启宿主）。
 * 不做确认对话框 —— 用户明确选了「点就生效」。
 */
const STATE_FILE = process.env.GSA_STATE_FILE
  || path.join(os.homedir(), ".gsa-egress.json");

function readState() {
  try {
    const j = JSON.parse(fs.readFileSync(STATE_FILE, "utf8"));
    return j && typeof j.enabled === "boolean" ? j : { enabled: true };
  } catch {
    return { enabled: true };            // 没有文件 = 默认开
  }
}

function writeState(patch) {
  const next = { ...readState(), ...patch, updated_at: new Date().toISOString() };
  try {
    fs.writeFileSync(STATE_FILE, JSON.stringify(next, null, 2) + "\n", { mode: 0o600 });
    return { ok: true, state: next };
  } catch (e) {
    return { ok: false, state: next, error: String((e && e.message) || e) };
  }
}

const ROUTE = "gsa-xiaomi-token-plan-cn";
const CREDENTIAL_REF = "XIAOMI_TOKEN_PLAN_CN_API_KEY";

// ── 拿到官方 profile 解析器（必须先注册钩子，再动态 import）──
// ESM 的静态 import 会被提升到模块顶部，所以这里只能用动态 import。
registerTsLoader();
const { resolveProfiles } = await import("@deepseek-ai/dsh-llm-pi-ai/src/config.ts");
// 同一个钩子顺带把官方的 auth 桥也放开：credentialStoreFrom / authContextFrom
// 让 pi-ai 的 ambient 发现与凭据记录走 DSH 凭据 seam，而不是空桩。
const { authContextFrom, credentialStoreFrom } = await import("@deepseek-ai/dsh-llm-pi-ai/src/auth.ts");

/**
 * 交给 `resolveProfiles` 的**原始** profile（`PiAiProviderProfile`）。
 *
 * 注意：**不能**带 `provider` 键 —— `rejectRemovedFields()` 会因为
 * "provider moved to the providers dict key" 直接把它拒掉；route key 是
 * `resolveProfiles` 的字典键，不是 profile 的字段。
 */
function buildProfileSpec() {
  return {
    displayName: "GSA MiMo (xiaomi-token-plan-cn)",
    api: "openai-completions",
    baseURL: "https://token-plan-cn.xiaomimimo.com/v1",
    apiKeyEnv: CREDENTIAL_REF,
    models: [
      {
        id: "mimo-v2.6-flash",
        name: "MiMo-V2.6-Flash",
        contextWindow: 1048576,
        maxTokens: 131072,
        input: ["text", "image"],
      },
    ],
    // 下面这些是显式值，不写也会由官方默认逻辑补上；写出来是为了让
    // GSA 的阈值语义可读（`deferred` 校验下 catalog 报错只留诊断、不抛）。
    streamIdleTimeoutMs: 30000,
    maxRequestImageBytes: 20 * 1024 * 1024,
    maxRequestImages: 20,
    imageOffloadCountQuantum: 5,
    requestImageBudgetCount: 20,
    requestImagePixelBudget: 4194304,
  };
}

/**
 * 官方解析出的 profile 快照。**整个插件实例共用一份**：
 * `PiAiAdapter.current()` 靠 `profiles()` 返回值的身份做 memo，
 * 每次返回同一个 Map 才不会每步重建 `Models` 集合。
 * @type {ReadonlyMap<string, import("@deepseek-ai/dsh-llm-pi-ai").ResolvedPiAiProviderProfile>}
 */
const resolvedProfiles = resolveProfiles({ [ROUTE]: buildProfileSpec() }, "deferred");

/** 继承 PiAiAdapter，只重写 stream —— 抽象类其余方法全部继承 */
class GsaAdapter extends PiAiAdapter {
  constructor(opts, gsaCfg, hooks = {}) {
    super(opts);
    this.gsaCfg = gsaCfg;
    this.gsaEnabled = hooks.isEnabled;   // 显式开关：每轮调一次，返回 false 就原样透传
  }

  async *stream(options) {
    // 显式开关（§9.1）：关了就原样透传，一个字节不动 —— 「点就生效」的最小语义。
    // 每轮读一次状态文件，所以工具改完**下一轮**就生效，不用重启宿主。
    if (this.gsaEnabled && !this.gsaEnabled()) {
      yield* super.stream(options);
      return;
    }
    // ★ 这就是 GSA 的出口：换一个 payload 对象，原 options 一个字节不动
    const next = gsaTransform(options, this.gsaCfg);
    yield* super.stream(next);
  }
}

/**
 * 按官方口径构造一个 `GsaAdapter`。`apply()` 和验收脚本走的是**同一条**构造路径，
 * 所以验收通过就等于线上这条构造路径通过。
 * @param {object} ctx cordis context（`resolveApiKey` / auth 桥都从它读 seam）
 * @param {object} gsaCfg gsaTransform 的配置
 * @returns {GsaAdapter}
 */
export function createGsaAdapter(ctx, gsaCfg) {
  const get = typeof ctx.get === "function" ? ctx.get.bind(ctx) : undefined;
  const logger = ctx.logger;

  /**
   * 从 **DSH 凭据库**取 key（Bug 2）。
   *
   * `resolveCredentialRef` 的顺序就是官方 `llm-pi-ai` 的顺序：
   * ① `ctx.get('credentials')`（LocalCredentialProvider 读 `$DSH_HOME/.credentials.yaml`）
   * ② 没有 service 才回落 launch environment。
   * 旧版只做 ② 且只读 `process.env`，而 host 进程里没有这个变量。
   *
   * 未命中抛 `MISSING_CREDENTIAL`：这是 seam 的契约，`listModels` 会据此
   * 返回 `[]`（"key 还没存，先别展示模型"），而不是把原始异常抛给调用方。
   * 错误文案只出现 **ref 名**，绝不出现 key 的值。
   */
  const resolveApiKey = async (_provider, profile) => {
    const configured = profile?.apiKeyEnv;
    const ref = typeof configured === "string" && configured.length > 0 ? configured : CREDENTIAL_REF;
    const value = await resolveCredentialRef(ctx, credentialRef(ref));
    if (value === undefined || value.length === 0) {
      throw new LlmError(
        `gsa-egress: no credential for provider route "${ROUTE}"; store ${ref} through the credentials`
          + " service (the web Models page writes it) or export it in the launching environment",
        "MISSING_CREDENTIAL",
      );
    }
    return value;
  };

  const adapter = new GsaAdapter(
    {
      profiles: () => resolvedProfiles,
      resolveApiKey,
      // 官方 auth 桥：pi-ai 的 ambient 发现读 DSH 凭据 seam，记录读写同理。
      auth: { credentials: credentialStoreFrom(ctx), authContext: authContextFrom(ctx) },
      // 与官方 apply 对齐的三条可选通路；mock/无该 seam 时自动退化为省略。
      prepareHeaders:
        typeof ctx.waterfall === "function"
          ? (request, headers) => ctx.waterfall("llm-pi-ai/request-headers", request, headers, () => headers)
          : undefined,
      resolveAttachments: () => get?.("attachments"),
      resolveImageAccess: (attachments, ref) =>
        resolveImageAttachmentAccess(attachments, (hostPath) => get?.("fs")?.processPathFromHostPath(hostPath), ref),
      onReplayDegrade: ({ provider, model, reason }) =>
        logger?.warn?.(
          `gsa-egress: unusable replay state on assistant history for route "${provider}/${model}";`
            + ` sending that message as provider-neutral content (${reason})`,
        ),
      onThinkingOmitted: ({ provider, model, count }) =>
        logger?.debug?.(`gsa-egress: omitted stale thinking from ${count} assistant message(s) for route "${provider}/${model}"`),
    },
    gsaCfg,
    { isEnabled: readState },
  );

  return adapter;
}

export default function apply(ctx) {
  const get = typeof ctx.get === "function" ? ctx.get.bind(ctx) : undefined;
  const logger = ctx.logger;

  const adapter = createGsaAdapter(ctx, {
    // gsaTransform 的配置（对应 harness 的 --card-mode / cap）
    thresholdTokens: Number(process.env.GSA_THRESHOLD ?? 6000),
    keepRecent: Number(process.env.GSA_KEEP_RECENT ?? 24),
    enabled: process.env.GSA_ENABLED !== "0",
  });

  // 用 ctx.get('llm') 而不是 ctx.llm —— 后者要求在 cordis 里声明 inject: ['llm']，
  // 本插件的 cordis.patch.yml 只注册 Loader 条目、不发布 service，声明不了注入。
  // （DSH 官方口径：optional 用 ctx.get(...)，hardDependency 才用 ctx.xxx）
  const llm = get?.("llm");
  if (!llm || typeof llm.registerAdapter !== "function") {
    logger?.warn?.("gsa-egress: ctx.llm 不可用，跳过路由注册");
    return;
  }
  const handle = llm.registerAdapter([ROUTE], adapter);
  ctx.effect(() => handle());

  // ── 显式开关工具（§9.1「点就生效」）────────────────────────
  // 不带参数 = 查询；带 on = 切换。写状态文件，stream() 下一轮读到即生效。
  // 用 ctx.get('tools') 而不是 ctx.tools —— 裸读服务属性在真 Cordis 上下文里会抛
  // 「cannot get property "tools" without inject」。打桩 ctx 看不出来，
  // 隔离实例首启才炸（B 路径第一轮就抓到）。
  const toolsSvc = typeof ctx.get === "function" ? ctx.get("tools") : undefined;
  if (toolsSvc && typeof toolsSvc.register === "function") {
    try {
      toolsSvc.register(defineTool({
        name: "gsa_switch",
        description:
          "查询或切换 GSA 出口治理开关（§9.1 显式开关）。不带参数=查询当前状态；"
          + "on=true 开、on=false 关。状态写入磁盘，**下一轮对话生效**，无需重启宿主。"
          + "关闭后本插件对 payload 原样透传（不折叠、不注入状态卡）。",
        parameters: {
          on: { type: "boolean", description: "要设置的目标状态；不传则只查询。" },
        },
        output: {
          schema: {
            type: "object",
            additionalProperties: false,
            properties: {
              enabled: { type: "boolean", required: true, description: "当前（含本次修改后）的开关状态。" },
              changed: { type: "boolean", required: true, description: "本次是否发生了状态变更。" },
              path: { type: "string", required: true, description: "状态文件路径。" },
              text: { type: "string", required: true, description: "人类可读摘要。" },
            },
          },
          render: (_a, v) => [{ type: "text", text: v.text }],
        },
        execute: async (args) => {
          const before = readState().enabled;
          const want = args && typeof args.on === "boolean" ? args.on : before;
          const changed = want !== before;
          const r = changed ? writeState({ enabled: want, by: "gsa_switch" }) : { ok: true, state: readState() };
          const now = r.state.enabled;
          return {
            enabled: now,
            changed,
            path: STATE_FILE,
            text: changed
              ? `GSA 已${now ? "开启" : "关闭"}（写入 ${STATE_FILE}），**下一轮生效**。`
                + (now ? "" : " 关闭后 payload 原样透传：不折叠、不注入状态卡。")
              : `GSA 当前${now ? "开启" : "关闭"}（未变更）。状态文件 ${STATE_FILE}`,
          };
        },
      }));
      logger?.info?.("gsa-egress: registered tool gsa_switch");

      // ── gsa_fork：按「第 N 轮结束」分叉当前会话（§9 插件级轻量实现）──
      // 走 ctx.remote.session.fork（controller 层），**不走 store 层的 data.fork** ——
      // 后者绕过 allowMigration 检查、workspace.attachSession、meta 归一化。
      toolsSvc.register(defineTool({
        name: "gsa_fork",
        description:
          "把当前会话按「第 N 轮结束」分叉出一个新会话（只读继承，不回写源）。"
          + "只接受**已闭合**的轮：会先在源会话事件里找该轮的 `turn/end`，"
          + "轮未闭合、seq 不连续、或源会话需要迁移时直接拒绝，**不会**调用 fork。"
          + "继承区间是**闭区间** `[0..atSeq]`；显式传 allowMigration=false，"
          + "因此不做迁移、子前缀与父逐字节一致。"
          + "注意：宿主对 mid-turn 切点是「接受 + 合成收尾」，而合成收尾会补出 "
          + "`tool/result` 并改掉子会话 prompt —— 所以本工具自己卡死 turn-end，不交给宿主。",
        parameters: {
          turn: { type: "integer", description: "目标轮号（1-based，与 turn/start {turn:1} 对齐）。" },
        },
        output: {
          schema: {
            type: "object", additionalProperties: false,
            properties: {
              ok: { type: "boolean", required: true, description: "是否成功分叉。" },
              forked: { type: "boolean", required: true, description: "是否真的产生了子会话。" },
              childId: { type: "string", required: true, description: "子会话 id；失败为空串。" },
              sessionId: { type: "string", required: true, description: "源会话 id（溯源）。" },
              turn: { type: "integer", required: true, description: "请求的轮号。" },
              atSeq: { type: "integer", required: true, description: "实际切点事件 seq（-1=未到映射阶段）。" },
              code: { type: "string", required: true, description: "失败错误码；成功为空串。" },
              text: { type: "string", required: true, description: "人类可读摘要与拒绝原因。" },
            },
          },
          render: (_a, v) => [{ type: "text", text: v.text }],
        },
        execute: async (args) => {
          // 当前会话 id：从 live initiator 拿（工具在会话内执行）
          const agents = typeof ctx.get === "function" ? ctx.get("agents") : undefined;
          const agent = agents && typeof agents.currentInitiator === "function"
            ? agents.currentInitiator() : undefined;
          const sessionId = agent && agent.session && agent.session.id;
          return gsaFork({ ctx, sessionId, turn: args && args.turn });
        },
      }));
      logger?.info?.("gsa-egress: registered tool gsa_fork");
    } catch (e) {
      logger?.warn?.(`gsa-egress: gsa_switch 工具注册失败（不影响路由）: ${String((e && e.message) || e)}`);
    }
  }

  logger?.info?.(
    `gsa-egress: registered route "${ROUTE}" ` +
      `(threshold=${process.env.GSA_THRESHOLD ?? 6000}, keep=${process.env.GSA_KEEP_RECENT ?? 24}, ` +
      `enabled=${process.env.GSA_ENABLED !== "0"})`,
  );
}

export { GsaAdapter, ROUTE, resolvedProfiles };
