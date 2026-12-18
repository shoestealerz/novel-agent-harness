# Internal Writer runtime

This package contains the services adapted from [OpenCode](../../README.md#relationship-to-opencode) for Novel Agent Harness. [The launcher](../../bin/novel.mjs) routes `novel` and `novel-agent` through [src/index.ts](src/index.ts). The entry point retains `writer`, `providers` (alias `auth`), `models` and `completion`. The production Writer benchmark uses the same entry point.

Follow the [source install](../../README.md#install-from-source) with Bun 1.3.14. From the repository root, `bun dev` launches Writer and `bun run writer -- --help` shows its internal commands. See [Contributing](../../CONTRIBUTING.md#development-setup) for package checks.

The checkout omits the upstream terminal UI and standalone `opencode` binary. The optional [stock benchmark](../writer-bench/TARGETS.md#stock-opencode) uses an external executable on `PATH` or `WRITER_BENCH_OPENCODE_BIN`.

The retained code carries the upstream [MIT license](../../LICENSE).
