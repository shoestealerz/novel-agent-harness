# A smaller source checkout for Novel Agent Harness

## Problem

The alpha still ships a full OpenCode development checkout. At `9d556a996` this comprises 6,898 tracked files and 116,370,355 bytes before installing dependencies. Separate apps, release infrastructure and development commands obscure the code that actually runs a novel.

## Goals and scope

Keep the linked `novel` and `novel-agent` commands, interactive chat, headless jobs, provider login and model selection, resumable sessions, story state, proposal review and explicit commits. Preserve Writer, the benchmark adapters, experiments, evidence, release checks, upstream attribution and license. Stock OpenCode remains an optional external benchmark control. History, existing releases, local credentials, manuscripts and ignored files are out of scope.

## Approach and interfaces

Follow the command router from `bin/novel.mjs` through the internal `writer`, `providers` (including `auth`), `models` and completion routes. Remove other upstream commands, GUI and terminal frontends, unrelated workspaces, publishing tools, static assets and their tests. Trace imports, runtime-loaded files, test fixtures, database migrations and plugin dependencies before trimming supporting packages. Retain shared services when removal would require replacing a Writer dependency. Regenerate the Bun lock from the reduced manifests and verify on an isolated install.

Keep the existing internal entry path used by production benchmarks. Root development commands should launch Writer. Subcommand help should use the linked novel command and omit the internal writer prefix. Drop the experimental code execution sandbox. Keep the in-process plugin API for authentication, including ChatGPT token refresh. Keep migrations in core, which already includes the standalone session metadata SQL change. Upstream app development scripts, coding commands and standalone distribution entry points are retired. No changes to novel formats, saved sessions, model prompts, scoring, Git history or credential paths.

## Verification

Compare Git trees and lockfile entries. Check CI references, repository links, CLI installation, help and dispatch, isolated local Git workspace flows and the Writer release test matrix including type checks, proposal-only permissions, corpus validation and smoke comparisons. Run both offline revision suites. Use synthetic data and local providers in tests. Verify the released tree with a frozen Bun install free of old workspace links.

## Open questions

None for the author. Keep any runtime dependency whose removal would compromise a supported path.

## Diff plan

| ID | Scope and files | Depends on |
| --- | --- | --- |
| D1 | Record the design in `specs/standalone-harness.md` | None |
| D2 | Remove upstream infrastructure, editor and agent presets, CI and supporting files in `.github`, `.opencode`, `.vscode`, `.zed`, `infra`, `github`, `nix`, `sdks`, `perf`, root flake, install, Docker and SST files, old upstream specs and CONTEXT.md | D1 |
| D3 | Align the root README, development and release guidance, and packages/opencode README and agent guidance with the retained source distribution | D1 |
| D4 | Narrow the executable and its dependency graph, packages, tests and install tooling in `packages/` (except D3 and D5 files), `bin/`, `script/`, `patches/`, root manifests, lockfile and build, lint and hook configuration | D1 |
| D5 | Replace two large test-only PNGs with synthetic data generated on demand in packages/opencode/test (image/image.test.ts, tool/read.test.ts, session/llm.test.ts, fixture helper, both PNGs). This preserves size-boundary checks while dropping 6.6 MB of assets. | D1 |
| D6 | Reconcile stale schema test inventory with the three existing session revert events in `packages/schema/test/event-manifest.test.ts`. Verify counts, event identities and order without changing the wire format. | D4 |
| D7 | Slim the offline test catalog in `packages/opencode/test/tool/fixtures/models-api.json` and verify model selection, provider, session and truncation tests against the retained samples. Generate byte-limit inputs in the adjacent read and truncation tests so JSON formatting cannot accidentally turn those into line-limit tests. Keep the live model catalog untouched. | D4, D5 |
| D8 | Verify a production-only frozen install and both linked aliases with real subcommand dispatch. Document a smaller install option in README.md and RELEASE.md, and exercise it in `script/verify-novel-cli.ts` and Writer CI. Keep the full development install for benchmark checks. | D3, D4 |
| D9 | Remove the remaining unreferenced files in packages/opencode/src (legacy bootstrap runtime, plugin installer, message and schema modules, unused prompts and utilities). Update stale examples in cli/effect-cmd.ts. Verify static and runtime references before deletion. | D4 |
| D10 | Use the shared serial CLI fixture for Writer subprocess tests in packages/opencode/test/cli/writer-process.test.ts, remove the parallel wrapper from test/lib/cli-process.ts and refresh the fixture comment in test/lib/test-provider.ts. | D9 |
| D11 | Replace the inherited CLI test process runner with Bun subprocesses and temporary directories in packages/opencode/test/lib/cli-process.ts. Keep the real Writer command, isolated data and SQLite paths, local HTTP provider, timeouts and output assertions. | D10 |
| D12 | Separate the Writer process suite from in-process tests in both Writer and alpha release workflows and add CI-only command timings in packages/opencode/test/lib/cli-process.ts. | D11 |

D2–D5 use separate file sets. Verify them together before publishing the reduced checkout.

The full suite reproduced outdated schema expectations on the original tree. The test catalog was the largest remaining file after D5 and embedding dependencies dominated development installs. These findings motivated D6–D8. A final import walk from the remaining command and test roots identified orphan modules for D9.

The Linux Writer job exceeded its deadline on the same headless resume case in two successive runs. Each case starts its own provider and several Bun processes. D10 uses the same serial scheduling on all platforms to bound peak work. Keep test coverage, time limits and runtime behavior unchanged. Verify the focused suite locally and on both CI platforms.

D10 cleared the Linux headless timeout, but the first interactive session then hit the outer deadline without a per-command failure. D11 gives Bun direct ownership of input, output and subprocess deadlines, isolates the fixture from real provider discovery and reports failures per command. This changes only the test driver.

The D11 Linux run still timed out in the first interactive case after the tool registry tests. Run the CLI subprocess file in a fresh Bun process to isolate the fixture from global state and prior work. Report just command names, completion and elapsed time in CI. Keep every test and deadline. Check the workflow commands locally, then inspect hosted results.
