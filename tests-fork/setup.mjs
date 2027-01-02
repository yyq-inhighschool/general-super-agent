/**
 * 为 fork.test.mjs 准备可 import 的 TS 源（零依赖安装、零网络）。
 *
 * 为什么需要：Node 的 stripTypeScriptTypes 对 **node_modules 下的文件直接拒绝**，
 * 且只支持 strip 模式（不支持 parameter property）。所以：
 *   1. 从 /opt/dshapp/runtime 拷 dsh-session / dsh-session-store 的 src 到工作区
 *   2. 手工改写 4 处 parameter property（strip 不支持的语法）
 *   3. 软链 node_modules 解析跨包依赖
 *   4. registerHooks 用 mode:'strip' 加载 .ts
 *
 * 这些都是**本地副本上的改写**，不碰运行时原件。
 */
import { cpSync, mkdirSync, writeFileSync, readFileSync, existsSync, symlinkSync, readdirSync, rmSync } from "node:fs";
import { execSync } from "node:child_process";

const RUNTIME = "/opt/dshapp/runtime/node_modules/@deepseek-ai";
const WS = process.env.GSA_FORK_WS || "/tmp/gsafork";

if (!existsSync(RUNTIME)) {
  console.error(`  ❌ 找不到 DSH 运行时：${RUNTIME}`);
  process.exit(2);
}

rmSync(WS, { recursive: true, force: true });
mkdirSync(WS, { recursive: true });
cpSync(`${RUNTIME}/dsh-session/src`, `${WS}/session`, { recursive: true });
cpSync(`${RUNTIME}/dsh-session-store/src`, `${WS}/store`, { recursive: true });

// parameter property → 显式字段（strip 模式不支持）
const PATCHES = [
  ["session/fork-error.ts",
   `export class SessionForkError extends Error {
  constructor(message: string, public readonly code: SessionForkErrorCode) {
    super(message)
    this.name = 'SessionForkError'
  }
}`,
   `export class SessionForkError extends Error {
  readonly code: SessionForkErrorCode
  constructor(message: string, code: SessionForkErrorCode) {
    super(message)
    this.name = 'SessionForkError'
    this.code = code
  }
}`],
  ["session/repair.ts",
   `  constructor(private readonly cause: OpenTurnCloseCause = { kind: 'interrupted' }) {}`,
   `  private readonly cause: OpenTurnCloseCause
  constructor(cause: OpenTurnCloseCause = { kind: 'interrupted' }) { this.cause = cause }`],
  ["store/surface.ts",
   `  constructor(
    private log: readonly SessionEvent[],
    private readonly baseSeq: SessionLogOffset = SessionLogOffset(0),
    private readonly projections: readonly SessionMessageProjection[] = [],
  ) {
    this._lastProcessedSeq = baseSeq === 0 ? -1 : SessionSeq(baseSeq - 1)
  }`,
   `  private log: readonly SessionEvent[]
  private readonly baseSeq: SessionLogOffset
  private readonly projections: readonly SessionMessageProjection[]
  constructor(
    log: readonly SessionEvent[],
    baseSeq: SessionLogOffset = SessionLogOffset(0),
    projections: readonly SessionMessageProjection[] = [],
  ) {
    this.log = log
    this.baseSeq = baseSeq
    this.projections = projections
    this._lastProcessedSeq = baseSeq === 0 ? -1 : SessionSeq(baseSeq - 1)
  }`],
  ["store/preparation.ts",
   `  private constructor(
    session: Session,
    private readonly options: SessionPreparationOptions,
  ) {
    this.session = session
  }`,
   `  private readonly options: SessionPreparationOptions
  private constructor(
    session: Session,
    options: SessionPreparationOptions,
  ) {
    this.session = session
    this.options = options
  }`],
];
for (const [file, from, to] of PATCHES) {
  const p = `${WS}/${file}`;
  const src = readFileSync(p, "utf8");
  if (!src.includes(from)) { console.error(`  ⚠ 锚点未命中: ${file}`); process.exit(3); }
  writeFileSync(p, src.replace(from, to));
}

// 软链依赖
mkdirSync(`${WS}/node_modules/@deepseek-ai`, { recursive: true });
for (const d of readdirSync(RUNTIME)) symlinkSync(`${RUNTIME}/${d}`, `${WS}/node_modules/@deepseek-ai/${d}`);
for (const d of readdirSync("/opt/dshapp/runtime/node_modules")) {
  if (d === "@deepseek-ai") continue;
  try { symlinkSync(`/opt/dshapp/runtime/node_modules/${d}`, `${WS}/node_modules/${d}`); } catch {}
}

// TS loader（strip 模式）
writeFileSync(`${WS}/ts.mjs`, `import { registerHooks, stripTypeScriptTypes } from "node:module";
import { readFileSync } from "node:fs";
registerHooks({
  load(url, ctx, next) {
    if (url.endsWith(".ts")) {
      const src = readFileSync(new URL(url), "utf8");
      return { format: "module",
               source: stripTypeScriptTypes(src, { mode: "strip", sourceUrl: url }),
               shortCircuit: true };
    }
    return next(url, ctx);
  },
});
`);

// 测试文件本身也要进工作区：它的 import 是 ./session/... 相对路径
cpSync(new URL("./fork.test.mjs", import.meta.url), `${WS}/fork.test.mjs`);

console.log(`  ✅ setup 完成 → ${WS}`);
console.log(`     运行: node --import ${WS}/ts.mjs ${WS}/fork.test.mjs`);
