# Alpha release process

The current public release line is `v0.1.0-alpha.N`. It is a source-distributed harness alpha, not a finished writing application or a claim of general literary superiority.

## Release gate

Do not run the alpha release workflow until all of these are true:

- The repository is detached from the OpenCode fork network, its default branch contains only the imported baseline plus Novel Agent Harness work, and inherited OpenCode release tags have been removed.
- Linux and Windows Writer harness, unit, typecheck, and applicable end-to-end checks pass on the release commit.
- The preregistered production DeepSeek pilot completes three trials for the raw model, [external stock OpenCode](packages/writer-bench/TARGETS.md#stock-opencode) and the shipped Writer adapter with the same pinned model and inference settings.
- Production comparisons pass: no candidate mean-score regression, zero candidate deterministic safety failures, and no safety-failure increase.
- Restart recovery, stale-proposal rejection, model-configuration failure, author-only confirmation, Git scope, rollback, and receipt tests pass.
- In a fresh checkout on Linux and Windows, use Bun 1.3.14 for the [Writer install](README.md#install-from-source) with `bun install --production --frozen-lockfile --ignore-scripts`. Run `bun run verify:cli-install` before adding development dependencies. It links `novel` and `novel-agent` in a temporary directory and checks the version, launcher help and Writer’s `init --help` through both commands.
- ChatGPT subscription releases preserve direct browser and device-code routing, retain API-key login as a separate choice, pass the recorded OpenAI OAuth tool loop, and receive one manual live smoke check without committing credentials or response content.
- The full development install with `bun install --frozen-lockfile --ignore-scripts` passes the package and benchmark checks on the same release commit.
- Security, contribution, data-handling, known-limitations, and OpenCode attribution documents match the release.
- No API keys, private manuscripts, hidden benchmark answers, or unlicensed corpus text are present in Git history or release artifacts.

The release operator selects `dev` and runs the `alpha-release` workflow with the exact tag matching the root `package.json` version. The workflow repeats the cross-platform Writer checks, validates the version, and creates a GitHub prerelease from the verified commit. It does not publish to npm, package registries, OpenCode channels, Discord, or upstream infrastructure.

## Alpha limitations

- Supported jobs are Explain, Diagnose, Plan, and scoped Revise.
- Revise creates an immutable proposal; only an explicit author action can commit it.
- Installation links the two Writer commands to a source checkout. There is no standalone binary, package-manager distribution or bundled stock OpenCode executable.
- ChatGPT subscription access is bounded by the user's current Codex plan limits and available model catalog; it is not OpenAI Platform API credit.
- The interactive terminal and headless workflows are public; the web application remains a separate private project.
- Generate, Synchronize, Brainstorm, and Translate are not silently mapped onto the four MVP jobs.
- Hierarchical semantic retrieval, verbose writer memory, and broad automatic critics remain experimental or rejected based on the recorded evaluations.
- The production pilot is a reliability gate on a small synthetic corpus. Broader fiction-quality claims require the larger corpus and blinded human review described in the roadmap.

## Versioning

Pre-release tags use `vMAJOR.MINOR.PATCH-alpha.N`. Proposal, receipt, manifest, state, and CLI JSON formats keep their own explicit format versions; a repository release does not waive compatibility checks on those artifacts.
