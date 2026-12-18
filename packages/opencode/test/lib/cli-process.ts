// Exercise the actual Writer CLI with an isolated home and a local HTTP provider.
import type { TestOptions } from "bun:test"
import { Effect, Scope } from "effect"
import { mkdtemp, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import path from "node:path"
import { TestLLMServer } from "./llm-server"
import { testProviderConfig } from "./test-provider"
import { it } from "./effect"

const opencodeRoot = path.resolve(import.meta.dir, "../../")
const cliEntry = path.join(opencodeRoot, "src/index.ts")

export const testModelID = "test/test-model"

function isolatedEnv(home: string, configJson: string): Record<string, string> {
  return {
    OPENCODE_TEST_HOME: home,
    HOME: home,
    XDG_CONFIG_HOME: path.join(home, ".config"),
    XDG_DATA_HOME: path.join(home, ".local/share"),
    XDG_STATE_HOME: path.join(home, ".local/state"),
    XDG_CACHE_HOME: path.join(home, ".cache"),
    OPENCODE_DB: path.join(home, "opencode-test.db"),
    OPENCODE_CONFIG_CONTENT: configJson,
    OPENCODE_DISABLE_PROJECT_CONFIG: "1",
    OPENCODE_PURE: "1",
    OPENCODE_DISABLE_AUTOUPDATE: "1",
    OPENCODE_DISABLE_AUTOCOMPACT: "1",
    OPENCODE_DISABLE_MODELS_FETCH: "1",
    OPENCODE_AUTH_CONTENT: "{}",
  }
}

export type RunResult = {
  readonly exitCode: number
  readonly stdout: string
  readonly stderr: string
  readonly durationMs: number
}

export type SpawnOpts = {
  readonly timeoutMs?: number
  readonly env?: Record<string, string>
  readonly stdin?: string
}

export type OpencodeCli = {
  readonly spawn: (args: string[], opts?: SpawnOpts) => Effect.Effect<RunResult>
  // Convenience assertion. Dumps captured stderr/stdout on mismatch so CI
  // failures are debuggable without re-running locally.
  readonly expectExit: (result: RunResult, expected: number, label?: string) => void
}

export type CliFixture = {
  readonly llm: TestLLMServer["Service"]
  readonly home: string
  readonly opencode: OpencodeCli
}

// Provisions a TestLLMServer + tmpdir + spawn helper and invokes fn. Cleans
// up the tmpdir on scope exit. TestLLMServer.layer is provided internally so
// the caller doesn't need to wire it up — the fixture's lifetime is tied to
// the surrounding Scope.
export function withCliFixture<A, E>(
  fn: (input: CliFixture) => Effect.Effect<A, E, Scope.Scope>,
): Effect.Effect<A, unknown, Scope.Scope> {
  return Effect.gen(function* () {
    const llm = yield* TestLLMServer
    const home = yield* Effect.acquireRelease(
      Effect.promise(() => mkdtemp(path.join(tmpdir(), "oc-cli-"))),
      (dir) => Effect.promise(() => rm(dir, { recursive: true, force: true, maxRetries: 20, retryDelay: 50 })),
    )
    const config = { ...testProviderConfig(llm.url), enabled_providers: ["test"] }
    const env = isolatedEnv(home, JSON.stringify(config))

    const spawn: OpencodeCli["spawn"] = (args, opts) =>
      Effect.promise(async (signal) => {
        const start = Date.now()
        const command = args.slice(0, 2).join(" ")
        if (process.env.CI) console.info(`Starting ${command}`)
        const child = Bun.spawn([process.execPath, "run", "--conditions=browser", cliEntry, ...args], {
          cwd: home,
          env: { ...process.env, ...env, ...opts?.env },
          stdin: opts?.stdin === undefined ? "ignore" : new Blob([opts.stdin]),
          stdout: "pipe",
          stderr: "pipe",
          timeout: opts?.timeoutMs ?? 45_000,
          killSignal: "SIGKILL",
          signal,
        })
        // Drain both streams while the child runs. The mock provider shares this event loop.
        const [exitCode, stdout, stderr] = await Promise.all([
          child.exited,
          new Response(child.stdout).text(),
          new Response(child.stderr).text(),
        ])
        const durationMs = Date.now() - start
        if (process.env.CI) console.info(`Finished ${command} in ${durationMs}ms`)
        if (child.signalCode) throw new Error(`${command} stopped by ${child.signalCode}: ${stderr.slice(-500)}`)
        return {
          exitCode,
          stdout: normalizeLines(stdout),
          stderr: normalizeLines(stderr),
          durationMs,
        }
      })

    const opencode: OpencodeCli = { spawn, expectExit }

    return yield* fn({ llm, home, opencode })
  }).pipe(Effect.provide(TestLLMServer.layer))
}

function normalizeLines(value: string) {
  return value.replaceAll("\r\n", "\n")
}

// Convenience for the common assertion pattern. Dumps stderr/stdout when
// the exit code doesn't match — saves debugging time on CI failures.
function expectExit(result: RunResult, expected: number, label = "opencode") {
  if (result.exitCode === expected) return
  const tail = (s: string, n: number) => (s.length > n ? "..." + s.slice(-n) : s)
  // eslint-disable-next-line no-console
  console.error(`[${label}] expected exit ${expected}, got ${result.exitCode} after ${result.durationMs}ms`)
  // eslint-disable-next-line no-console
  console.error(`[${label}] stderr (last 2000):\n${tail(result.stderr, 2000)}`)
  // eslint-disable-next-line no-console
  console.error(`[${label}] stdout (last 500):\n${tail(result.stdout, 500)}`)
  throw new Error(`${label}: expected exit ${expected}, got ${result.exitCode}`)
}

// Each case owns an HTTP provider and starts multiple Bun processes.
// Run cases serially so they do not compete for the same CI runner.
export const cliIt = {
  live: <A, E>(
    name: string,
    body: (input: CliFixture) => Effect.Effect<A, E, Scope.Scope>,
    opts?: number | TestOptions,
  ) => it.live(name, () => withCliFixture(body), opts),
}
