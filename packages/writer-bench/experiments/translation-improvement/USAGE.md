# Proofread a translated chapter locally

The experimental `revise` command takes an existing English draft, proposes small corrections and creates a separate reading copy. It never modifies the input file. Use the optional Chinese text only when it covers the same chapter or passage. You can read the proposed edits offline.

## Try it

Use Node 22.18+ and Bun 1.3.14+ in the checked-out workspace. The HTML reader also needs Python 3.9+. Set `PYTHON` to an executable if the command on your system is not `python3`. The local server must implement chat completions with token counts and a finish reason. Use a server you control. See [the tested MLX setup](BASELINES.md) for the model revision and runtime details.

From the repository root, with the model server running, execute the following in a shell.

```sh
cd packages/writer-bench
export WRITER_BENCH_BASE_URL=http://127.0.0.1:18238/v1
export WRITER_BENCH_MODEL=default_model
export WRITER_BENCH_MAX_TOKENS=1024
model=mlx-community/Qwen3-4B-Instruct-2507-4bit@50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b
NO_PROXY='127.0.0.1,[::1]' no_proxy='127.0.0.1,[::1]' bun run revise --input "$HOME/chapters/english.txt" \
  --out "$HOME/chapters/review-01" --model-id "$model"
```

Provide the actual model revision loaded on the server. It is recorded for reproducibility. The endpoint accepts only HTTP loopback IP addresses and rejects redirects. Neither the command nor the bench needs hosted API credentials. The command bypasses environment proxies for this invocation. Keep that prefix when Node uses proxy settings, and check that the server itself processes text locally.

| Option | When to use it |
| --- | --- |
| `--source PATH` | Provide the corresponding Chinese text as read-only evidence for every window. Keep it short enough for your model. |
| `--style` | Generate an additional, broader edit for comparison. It costs an extra pass. It cannot change the proofreading copy. |
| `--no-reader` | Skip the Python HTML generator. The proposal, summary, and model records still appear. |
| `--help` | Print the command syntax. |

Use UTF-8 plain text. Each nonblank line is a paragraph. Join hard-wrapped lines before editing if they belong to one paragraph. The output parent directory must exist. Choose a fresh folder outside Git. No EPUB is required. For the separate study on specific EPUB editions see [the corpus guide](corpus/README.md).

## Review the output

Start with `review.html`. Compare the input with the proofread version. Use the proposal selector to view the optional broader pass called `sparse-guarded`. Pay attention to the difference between a valid decision to leave the paragraph alone and a rejected model response.

- `proposal.txt` contains the conservative reading copy, preserving original blank lines, indentation and line endings.
- `summary.json` records the original and proposed file hashes, the changed paragraph IDs, review counts, failed windows and the run receipt.
- `proofread/records.jsonl` holds the full audit. Each entry contains the input and returned text, accepted edits, token use and latency. The data under `response.artifacts.data` includes attempts, rejected lines, withheld IDs and the review queue. A response has at most one format retry.
- Other files include private input tasks and per-batch receipts. Keep the entire folder private. The HTML includes the chapter and any supplied source text.

The proofreader does not guarantee that every issue will be found. It often leaves a polished passage unchanged. Multiword rewrites and suspected changes to names, dialogue, numbers, chronology and other protected details can be withheld. It may also accept a fluent but incorrect correction. Review the English and consult the Chinese before adopting any suggestion. Never treat a count of changed words as a quality score.

## A small example

An original fixture used three short paragraphs. One line read “At dusk, the gates was still shut.” The local run proposed “At dusk, the gates were still shut.” It missed a doubled article on the next line. The copy preserved the source file's byte order mark, Windows line endings, blank lines and spaces. See [the evaluation protocol](EVALUATION.md) for how the larger tests count such misses.
