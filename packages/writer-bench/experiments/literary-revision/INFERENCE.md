# Private structured inference

[P4 design](DESIGN.md) · Python 3.11+ on POSIX · standard library only

Use an existing signed-in Codex CLI. Set `LITERARY_CODEX_BIN` to the executable when the default `codex` on PATH lacks the requested model or flags. Version `0.178.0-alpha.5` passed a synthetic call with GPT-6.3 Astra at high effort and an exact local replay. Keep the CLI build fixed across comparisons.

From this directory, a synthetic example uses a private output root outside Git.

```python
import os
from pathlib import Path
from inference import run_model

schema = {
    "type": "object",
    "properties": {"value": {"type": "integer"}},
    "required": ["value"],
    "additionalProperties": False,
}
out = Path(os.environ["PRIVATE_ROOT"]) / "smoke" / "attempt-1"
result = run_model("Output 3 plus 4 as value. No tools.", schema, out,
                   model="gpt-6.3-astra", effort="high")
assert result["answer"] == {"value": 7}
```

## Execution

Each new call starts one ephemeral read-only CLI process in a disposable directory containing only the schema. The prompt goes to stdin. The CLI skips user config, disables search and common tool features, and receives instructions to use only supplied text. The runner accepts one complete turn with optional reasoning events, one final agent message, usage and exit code zero. Tool events or unexpected events invalidate the attempt. These checks validate the transcript after execution. They cannot guarantee what a CLI or its backend does internally. Use a trusted executable.

The root schema must be an object. Give every field an explicit type, require all fields and set `additionalProperties` to false on every object. The local validator supports arrays with `items`, strings, integers, numbers, booleans, null, enums, length and item count bounds, numeric minimum and maximum, titles and descriptions. Unsupported keywords fail before launch. The model service can impose additional restrictions. Callers must separately verify evidence, IDs, coverage and other task-specific constraints.

## Resume and accounting

Use a fresh path per attempt. The runner creates the call directory with mode 0700 or checks that an existing directory is owner-only. A directory lock serializes concurrent requests for the same path. The default 600-second timeout covers communication with the CLI after acquiring the lock. The subprocess group is killed on timeout.

The owner-only `receipt.json` starts in `running` state before launch and is replaced atomically on success or failure. It holds the model, effort, version, a SHA-256 digest of CLI arguments, prompt and schema in supplied key order, and a checksum covering the full record including any answer. Checksums detect corruption. They do not authenticate a writer or pin the executable. A completed match is revalidated locally, even offline. Changed inputs, damaged records, failed attempts or interrupted runs raise `InferenceError`. Keep the failed receipt and use a separate numbered directory for an explicit retry. The adapter never automatically resubmits a call.

Results contain `answer`, original wall time in `seconds`, `cached` and `usage`. Usage contains `input_tokens`, `cached_input_tokens`, `output_tokens` and `reasoning_output_tokens`. Count each receipt once. Cached inputs and reasoning are subsets of input and output respectively. A local replay incurs no new model usage. Failed receipts retain elapsed time, a sanitized reason and valid final usage when available. Missing usage means unknown cost. Keep receipts private. The runner neither prints nor saves CLI event streams, stderr or raw prompts.

Run `python3.11 -B -m unittest` here for offline tests, including a synthetic executable that exercises process isolation, concurrent resume, failure handling and receipt integrity.

### Resuming a failed study invocation

The higher-level commands also accept `--retry-failed N`. With the default 0, failures stop the run. After inspecting a failed attempt, repeat the identical command with `--retry-failed 1` to reuse prior successes and allow a separate attempt for each verified failed request. The retry directory has a suffix such as `-retry-1`. Keep using that flag for replays. A new failure stops that invocation. Inspect it before increasing the allowed number of existing failures. A running receipt or a mismatch always stops the process.

The stage total includes failed attempts with known usage and time. `unknown_usage` counts attempts whose tokens were unavailable. In that situation the cost is a lower bound. Canceled jobs can leave a partial stage. Report failures from those private receipts even when no stage summary exists.
