# Local revision controls

Use these commands from `packages/writer-bench` with Node 22.18+ after installing the locked workspace. Keep the private directory outside any checkout. All commands propose text only. The run directory contains complete private tasks, model responses, paths, checks and manifests. Never publish it.

## Try the original fixtures offline

```sh
umask 077
private=$(mktemp -d)
study=experiments/translation-improvement
node --experimental-strip-types src/cli.ts run \
  --suite "$study/fixtures/smoke.jsonl" --targets "$study/fixtures/controls.json" \
  --target identity --out "$private/identity"
```

Identity returns every input paragraph unchanged. A high shape score is expected even when the English is poor. The shape and length checks in the base runner measure formatting only. Use the study diagnostics and blinded comparisons for editing outcomes.

## Prepare private tasks

After the corpus import, set `books` to its output directory. Select one split and corpus explicitly.

```sh
node --experimental-strip-types src/translation/tasks.ts \
  --input "$books/development.jsonl" --split development --corpus ri \
  --out "$private/ri-sample.jsonl"
node --experimental-strip-types src/translation/tasks.ts \
  --input "$books/development.jsonl" --split development --corpus ml \
  --chapters 1595 --coverage full --out "$private/ml-chapter.jsonl"
```

A window contains up to 250 whitespace-delimited words without breaking paragraphs. A short final window under a quarter of the budget folds into its predecessor if the latter is within budget. A single oversized paragraph is never cut. Internal line breaks in an English paragraph become spaces in the model view only. Paragraph IDs are one-based within a chapter.

The default sample takes one window per chapter. Index it from zero by the first four bytes of SHA-256 of `revision-v1/{corpus}-{chapter}`, read as an unsigned big-endian integer modulo the window count. Full coverage uses all windows in order. These are local edits within a chapter, with no claim of long-range coherence from window-level scores. Every bilingual window carries the complete matching Chinese chapter as read-only evidence. This avoids assuming identical sentence or paragraph boundaries. It does increase input cost and does not guarantee the model located the right source passage.

## Run a same-model control

Set an explicit loopback chat-completions server. No keys, redirects, remote providers, tool calls or automatic retries are needed. The study machine uses [MLX LM](https://github.com/ml-explore/mlx-lm) 0.32.2 with [Qwen3 4B Instruct 2507, four-bit MLX conversion](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit/tree/50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b). The small local model allows repeated paired experiments without uploading novels. Results are specific to this model and configuration.

```sh
# In a separate terminal, with the pinned weights in a local directory
HF_HUB_OFFLINE=1 mlx_lm.server --model "$weights" --host 127.0.0.1 --port 18238 \
  --allowed-origins http://127.0.0.1:18238 --prompt-cache-size 2

# In the benchmark shell
export WRITER_BENCH_BASE_URL=http://127.0.0.1:18238/v1
export WRITER_BENCH_MODEL=default_model
export WRITER_BENCH_MAX_TOKENS=1024
model=mlx-community/Qwen3-4B-Instruct-2507-4bit@50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b
NO_PROXY='127.0.0.1,[::1]' no_proxy='127.0.0.1,[::1]' node --experimental-strip-types src/translation/baseline-run.ts \
  --suite "$study/fixtures/smoke.jsonl" --out "$private/direct" \
  --strategy direct --model-id "$model"
```

The inline proxy exclusions apply only to that command. Keep them on all model and reviewer invocations when using a proxy-enabled Node environment. Confirm that the server runs inference locally.

Use the actual loaded model revision for `--model-id`. The runner records the supplied identity and cannot verify a server's weights. Greedy decoding uses temperature zero. The direct control gets an explicit literary editing brief, the same English and the same source evidence available to the candidate. The model returns plain English, one paragraph per line. Blank separators and edge whitespace are ignored. Empty or truncated completions get empty scored output. Wrong paragraph counts retain the text for diagnostic scoring without proposing any mapped edits. The raw completion is kept separately.

The checkpoint command also accepts `--strategy identity` without a model. Each five-task shard runs through Writer Harness Bench. Repeating a command verifies the suite, configuration, code, record digests and exact membership before reusing completed shards. Interrupted or failed shards remain in pending directories. Review those before rerunning and account for any repeated calls separately. Use a new directory after a code or configuration change. The merged records file appears after all shards complete. A single operator should own each output directory.

On the study Mac, the first synthetic smoke failed to load Metal kernels on macOS 26.0 with MLX 0.32.5. Setting `MLX_METAL_GPU_ARCH=applegpu_g16g` for the server process alone selected compatible kernels. The unchanged eight-task fixture then completed. Keep that process setting constant when reproducing these runs. The 4-bit [Gemma 4 E4B reviewer](https://huggingface.co/mlx-community/gemma-4-e4b-it-4bit/tree/475b9088d29754a3379866cf5aeb6b41acd313c2) uses the same runtime on a separate port with `--chat-template-args '{"enable_thinking":false}'`. The default template exhausted the short verdict budget on its initial calibration attempt. These two startup attempts remain outside the scored comparisons.
