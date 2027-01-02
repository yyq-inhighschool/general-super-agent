/**
 * 假 OpenAI 兼容服务器 —— 只绑 127.0.0.1，零真实凭据。
 *
 * 行为（两轮）：
 *   第 1 轮（消息里没有 gsa_fork 的 tool 结果）→ 发 tool_calls 调 gsa_fork({turn:1})
 *   第 2 轮（消息里有 gsa_fork 的结果）        → 回纯文本收尾
 *
 * SSE 结构按 pi-ai 的实现走：`openai-completions.js:136` 用官方 openai SDK
 * （client.chat.completions.create），`:380` 解析 choice.delta.tool_calls ——
 * 所以这里说**标准 OpenAI Chat Completions SSE** 即可，不用逆向 DSH。
 */
import { createServer } from "node:http";
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";

const PORT = Number(process.env.FAKE_PORT || 18099);
const LOG = [];
let n = 0;
let agentReq = 0;

const chunk = (delta, finish = null) =>
  `data: ${JSON.stringify({
    id: "chatcmpl-fake", object: "chat.completion.chunk",
    created: Math.floor(Date.now() / 1000), model: "fake-model",
    choices: [{ index: 0, delta, finish_reason: finish }],
  })}\n\n`;

function sse(events) { return events.join(""); }

function respond(messages, tools) {
  n++;
  const flat = JSON.stringify(messages);
  const hasForkResult = flat.includes("gsa_fork") && flat.includes("childId");
  const hasImg = flat.includes("image") || messages.some(m => Array.isArray(m.content)
    && m.content.some(b => b && b.type === "image_url"));

  // 第 2 轮：回文本收尾
  if (hasForkResult) {
    LOG.push({ n, kind: "text", note: "gsa_fork 已返回，收尾" });
    return sse([
      chunk({ role: "assistant" }),
      chunk({ content: "FORK_DONE：gsa_fork 已执行，子会话已创建。" }),
      chunk({}, "stop"),
      "data: [DONE]\n\n",
    ]);
  }

  // 两阶段由**模式文件**控制（比数请求次数可靠）：
  //   /tmp/gsa-b/mode = "text" → 一律回文本（阶段 1：让 turn 1 正常闭合）
  //   /tmp/gsa-b/mode = "fork" → 发 tool_calls 调 gsa_fork（阶段 2）
  const hasTool = Array.isArray(tools) && tools.some(t => t && t.function && t.function.name === "gsa_fork");
  let mode = "text";
  try { mode = readFileSync("/tmp/gsa-b/mode", "utf8").trim(); } catch {}
  if (hasTool && mode === "text") {
    LOG.push({ n, kind: "text", note: "mode=text → 回文本（turn 1 闭合）" });
    return sse([
      chunk({ role: "assistant" }),
      chunk({ content: "TURN1_DONE" }),
      chunk({}, "stop"),
      "data: [DONE]\n\n",
    ]);
  }
  // 封顶：超过 N 次仍拿不到 fork 结果就回文本，避免死循环
  if (n > 20) {
    LOG.push({ n, kind: "text", note: "超过封顶，回文本收尾" });
    return sse([
      chunk({ role: "assistant" }),
      chunk({ content: `GAVE_UP_AFTER_${n}` }),
      chunk({}, "stop"),
      "data: [DONE]\n\n",
    ]);
  }
  // 第 1 轮：发 tool_calls（只挑 gsa_fork）
  const hasForkTool = Array.isArray(tools) && tools.some(t => t && t.function && t.function.name === "gsa_fork");
  if (hasForkTool) {
    LOG.push({ n, kind: "tool_calls", note: "发 gsa_fork({turn:1})" });
    return sse([
      chunk({ role: "assistant" }),
      chunk({ tool_calls: [{ index: 0, id: "call_" + randomUUID().slice(0, 8),
        type: "function",
        function: { name: "gsa_fork", arguments: JSON.stringify({ turn: 1 }) } }] }),
      chunk({}, "tool_calls"),
      "data: [DONE]\n\n",
    ]);
  }

  LOG.push({ n, kind: "text", note: "无 gsa_fork 工具，回普通文本" });
  return sse([
    chunk({ role: "assistant" }),
    chunk({ content: `FAKE_ROUND_${n} ok` }),
    chunk({}, "stop"),
    "data: [DONE]\n\n",
  ]);
}

const srv = createServer((req, res) => {
  if (req.method === "GET" && req.url === "/__log") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(LOG, null, 1)); return;
  }
  if (req.method !== "POST" || !String(req.url).includes("/chat/completions")) {
    res.writeHead(404); res.end(); return;
  }
  let body = "";
  req.on("data", (c) => (body += c));
  req.on("end", () => {
    let p = {}; try { p = JSON.parse(body); } catch {}
    LOG.push({ n: "REQ", kind: "request",
      note: `stream=${p.stream} tools=${(p.tools||[]).map(t=>t.function&&t.function.name).join(",")||"无"} msgs=${(p.messages||[]).length}` });
    const payload = respond(p.messages || [], p.tools);
    const stream = p.stream !== false;
    res.writeHead(200, {
      "content-type": stream ? "text/event-stream" : "application/json",
      "cache-control": "no-cache",
    });
    if (stream) { res.end(payload); }
    else {
      // 非流式：从 SSE 里抽一段拼成标准 JSON
      res.end(JSON.stringify({
        id: "chatcmpl-fake", object: "chat.completion",
        created: Math.floor(Date.now() / 1000), model: "fake-model",
        choices: [{ index: 0, message: { role: "assistant", content: "FAKE_OK" },
                    finish_reason: "stop" }],
        usage: { prompt_tokens: 10, completion_tokens: 5, total_tokens: 15 },
      }));
    }
  });
});

srv.listen(PORT, "127.0.0.1", () => console.log(`  ✅ 假 provider 监听 127.0.0.1:${PORT}`));
