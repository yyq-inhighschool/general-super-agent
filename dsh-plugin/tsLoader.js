/**
 * ═══════════════════════════════════════════════════════════════
 * tsLoader — 让本插件能 import @deepseek-ai/dsh-llm-pi-ai 的 TS 源码
 * ═══════════════════════════════════════════════════════════════
 *
 * 【为什么需要它】
 *   本插件必须拿到官方的 `resolveProfiles(providers, 'strict'|'deferred')`
 *   才能造出**形状正确**的 `ResolvedPiAiProviderProfile` —— 缺了它，
 *   `profile.modelErrors` 是 undefined，`PiAiAdapter.modelOf` 第一行就
 *   `TypeError: Cannot read properties of undefined (reading 'get')`。
 *
 *   `resolveProfiles` 编译进了 `lib/index.js` 但**没有导出**（包只导出
 *   `Config, PiAiAdapter, apply, inject, name, supportedProtocols`）。
 *   不过包的 exports map 里写死了 `"./src/*": "./src/*"` —— 官方**故意**
 *   暴露 TS 源码，`src/config.ts:495` 就是 `resolveProfiles` 的本体。
 *
 * 【卡在哪】
 *   Node 拒绝为 `node_modules` 下的 `.ts` 剥类型：
 *     `Stripping types is currently unsupported for files under node_modules`
 *   这是 Node 的默认 loader 的策略，不是包的限制。
 *
 * 【怎么过的】
 *   用 Node 公开的 `node:module` `registerHooks()` 挂一个同步 load 钩子，
 *   只接管**这一个包**的 `src/*.ts`：读原文 → `stripTypeScriptTypes()`
 *   剥掉类型 → 以 `format: 'module'` 交回。其余 URL 一律 `nextLoad()`
 *   原样透传，不碰 DSH 自己加载的任何模块。
 *
 *   没有复制、没有改写、没有 fork 包里的任何文件；每次 import 读的都是
 *   `node_modules` 里那份原文，DSH 升级后自动跟着走。
 *
 * 【安全边界】
 *   - 只匹配 `/@deepseek-ai/dsh-llm-pi-ai/src/*.ts`，别的包、别的文件不受影响。
 *   - 钩子幂等：`registerTsLoader()` 调几次只注册一次。
 *   - 只在**本插件的 ESM 求值阶段**注册，且只影响其后新发起的 import。
 */
import { registerHooks, stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";

/** 只认这一个包的 TS 源码目录；正则而非前缀，符号链接/真实路径两种形态都命中。 */
const PI_AI_SRC = /\/@deepseek-ai\/dsh-llm-pi-ai\/src\/[^?#]+\.ts$/;

let registered = false;

/**
 * `stripTypeScriptTypes` 是实验特性，首次调用会往 stderr 打一条
 * ExperimentalWarning。它只跟"我们自己剥类型"这件事有关，对宿主没有信息量，
 * 所以只在调用的那一下临时摘掉 emitWarning，调完立刻还原 —— 不常驻、
 * 不吞其它任何警告。
 */
function stripQuiet(source, url) {
  const emit = process.emitWarning;
  process.emitWarning = function suppressed(warning, ...rest) {
    const text = typeof warning === "string" ? warning : warning?.message;
    if (typeof text === "string" && text.includes("stripTypeScriptTypes")) return;
    return emit.call(process, warning, ...rest);
  };
  try {
    return stripTypeScriptTypes(source, { mode: "strip", sourceUrl: url });
  } finally {
    process.emitWarning = emit;
  }
}

/** 注册（幂等）。必须在 `import('.../src/config.ts')` **之前**调用。 */
export function registerTsLoader() {
  if (registered) return;
  registered = true;
  registerHooks({
    load(url, context, nextLoad) {
      if (PI_AI_SRC.test(url)) {
        return {
          format: "module",
          shortCircuit: true,
          source: stripQuiet(readFileSync(new URL(url), "utf8"), url),
        };
      }
      return nextLoad(url, context);
    },
  });
}
