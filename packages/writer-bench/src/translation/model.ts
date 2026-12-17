import { requireObject, requireString } from "../contracts.ts"

export type Message = { role: "system" | "user"; content: string }

// Private manuscripts must not fall through to a hosted API or follow a redirect.
export function localEndpoint(value: string | undefined) {
  const url = new URL(requireString(value, "WRITER_BENCH_BASE_URL"))
  if (url.protocol !== "http:" || !["127.0.0.1", "[::1]"].includes(url.hostname)
    || url.username || url.password || url.search || url.hash || !/^\/v1\/?$/.test(url.pathname)) {
    throw new Error("Expected a loopback http://127.0.0.1:PORT/v1 endpoint")
  }
  return new URL("/v1/chat/completions", url)
}

export function completionResult(data: unknown) {
  const result = requireObject(data, "completion")
  const choice = requireObject(Array.isArray(result.choices) ? result.choices[0] : undefined, "choice")
  const message = requireObject(choice.message, "message")
  const text = typeof message.content === "string" ? message.content : ""
  const reason = requireString(choice.finish_reason, "finish reason")
  const usage = requireObject(result.usage, "usage")
  return {
    text,
    reason,
    complete: reason === "stop" && !!text.trim() && !message.tool_calls,
    usage: { inputTokens: tokenCount(usage.prompt_tokens), outputTokens: tokenCount(usage.completion_tokens) },
  }
}

function tokenCount(value: unknown) {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) throw new Error("Invalid token count")
  return value
}

export async function localCompletion(messages: Message[]) {
  const model = requireString(process.env.WRITER_BENCH_MODEL, "WRITER_BENCH_MODEL")
  const maxTokens = Number(process.env.WRITER_BENCH_MAX_TOKENS ?? "1024")
  if (!Number.isSafeInteger(maxTokens) || maxTokens < 1 || maxTokens > 8192) throw new Error("Invalid token limit")
  const response = await fetch(localEndpoint(process.env.WRITER_BENCH_BASE_URL), {
    method: "POST",
    headers: { "content-type": "application/json" },
    redirect: "error",
    body: JSON.stringify({ model, messages, temperature: 0, max_tokens: maxTokens, stream: false }),
    signal: AbortSignal.timeout(180_000),
  })
  if (!response.ok) throw new Error(`Local model failed with HTTP ${response.status}`)
  return { ...completionResult(await response.json()), model, maxTokens }
}
