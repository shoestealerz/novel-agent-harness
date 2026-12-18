import { spawnSync } from "node:child_process"
import { mkdtempSync, rmSync } from "node:fs"
import { tmpdir } from "node:os"
import path from "node:path"
import packageJson from "../package.json"

const root = path.resolve(import.meta.dir, "..")
const install = mkdtempSync(path.join(tmpdir(), "novel-cli-install-"))
const env = { ...process.env, BUN_INSTALL: install }

try {
  run(process.execPath, ["link"], root, env)

  for (const name of ["novel", "novel-agent"]) {
    const executable = path.join(install, "bin", process.platform === "win32" ? `${name}.exe` : name)
    const version = run(executable, ["--version"], install, env).stdout.trim()
    if (version !== packageJson.version) {
      throw new Error(`Expected ${name} --version to print ${packageJson.version}, received ${JSON.stringify(version)}`)
    }

    const help = run(executable, ["--help"], install, env).stdout
    if (!help.includes("interactive Writer agent")) throw new Error(`${name} did not render its launcher help`)

    // Top-level help is built into the launcher. This must load the Writer runtime.
    const init = run(executable, ["init", "--help"], install, env)
    const usage = init.stdout + init.stderr
    if (!/^novel init\r?$/m.test(usage) || !usage.includes("--chapter")) {
      throw new Error(`${name} init --help did not render Writer initialization options`)
    }
    console.log(`Verified linked ${name} ${packageJson.version}`)
  }
} finally {
  rmSync(install, { recursive: true, force: true })
}

function run(command: string, args: string[], cwd: string, environment: NodeJS.ProcessEnv) {
  const result = spawnSync(command, args, { cwd, env: environment, encoding: "utf8" })
  if (result.status !== 0) {
    throw new Error(
      `${command} ${args.join(" ")} failed (${result.status})\n${result.stdout ?? ""}\n${result.stderr ?? ""}`,
    )
  }
  return result
}
