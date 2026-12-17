# Revising English fiction against Chinese

Use [the chapter command](USAGE.md) to compare a proposed English revision with the supplied translation and Chinese source. It works on paired plain-text chapters. It creates a separate reading copy, a paragraph comparison and a list of concerns for review. Signed-in Codex processes both texts remotely. Keep the files and reports private.

[Held-back results](RESULTS.md) · [What the benchmarks measure](BENCHMARKS.md) · [Decision history](DEVELOPMENT.md) · [Frozen protocol](PREREGISTRATION.md)

## Which method?

| Option | Editing stages | What changes |
| --- | ---: | --- |
| `direct` | 1 | The same strong model makes a general bilingual revision. |
| `line` | 2 | A second editor revises for voice and rhythm with Chinese evidence. |
| `precision` | 3 | After line, check for specific factual discrepancies and make narrow repairs. |
| `fourth` | 6 | After line, apply four successive phrase edits. This is the primary method in the frozen study. |

The name fourth counts phrase passes. The six stages are direct, line, refine, repeat, third and fourth. The same Chinese focus and adjacent material remain available through those stages. Earlier reviewers' judgments stay out of editing. Alignment and optional source review each cost extra. The [usage guide](USAGE.md) lists the other experimental methods and how to resume a run.

The [earlier proofreader](../translation-improvement/README.md) targets mechanical errors in English and can run locally. This study targets literary prose with mandatory Chinese evidence. Both workflows require review. The [professional post-editing diagnostic](EXTERNAL.md) found excessive rewriting when applying the literary editor outside fiction.

## Reproduce the experiment

The [design](DESIGN.md) records the design changes and reasons for trying each method. Start with the [paired corpus](CORPUS.md) or [earlier edition](TRANSFER.md). Manuscripts and generated prose are deliberately absent from this repository. Without the private editions, the synthetic checks and numeric reports are available. The [external adapter](EXTERNAL.md) has separate data requirements.

Run locally from this directory with Python 3.11 or newer. The first command exercises synthetic tests without an account. The digest check covers the frozen study implementation and protocol. Verifying the private input digests separately requires the original files.

```sh
python3.11 -B -m unittest
python3.11 -B - <<'PY'
from hashlib import sha256
from pathlib import Path
import json

lock = json.loads(Path("freeze.json").read_text())
files = dict(lock["implementation_sha256"])
files["PREREGISTRATION.md"] = lock["protocol_sha256"]
for name, expected in files.items():
    if sha256(Path(name).read_bytes()).hexdigest() != expected:
        raise SystemExit("Different digest for " + name)
print("Verified", len(files), "files")
PY
```

### Generate candidates

These commands use signed-in inference. Set `d` to an owner-only directory outside Git. Set `chapters` and `glossary` to the pinned files. For the earlier edition use the prepared cases instead of running cases.py. The original control makes no generation requests.

```sh
set -e
umask 077
python3.11 -B cases.py --chapters "$chapters" --glossary "$glossary" --out "$d"
edit_stage() {
  python3.11 -B "$@" --cases "$d/cases.jsonl" --model gpt-6.3-astra --effort high --batch 4
}
edit_stage edit.py --method original --out "$d/original"
edit_stage edit.py --method direct --out "$d/direct"
edit_stage line.py --direct "$d/direct/proposals.jsonl" --out "$d/line"
edit_stage refine.py --line "$d/line/proposals.jsonl" --out "$d/refine"
edit_stage repeat.py --refine "$d/refine/proposals.jsonl" --out "$d/repeat"
edit_stage repeat.py --repeat "$d/repeat/proposals.jsonl" --out "$d/third"
edit_stage repeat.py --third "$d/third/proposals.jsonl" --out "$d/fourth"
```

### Score the same readings

Set `second` to a different, fresh private directory for the second model. Use a new seed for each rubric and comparison, generated automatically in an empty comparison directory. The [paired scorer](BLIND.md) keeps order disagreements in the denominator. Control and candidate switch sides for the second presentation. The [independent audit](FIDELITY.md) checks changes against the original.

```sh
mkdir -m 700 "$second"
cp "$d/cases.jsonl" "$second/cases.jsonl"
compare_pair() {
  for axis in prose fidelity; do
    python3.11 -B evaluate.py --cases "$d/cases.jsonl" \
      --left "$d/$1/proposals.jsonl" --right "$d/$2/proposals.jsonl" \
      --rubric "$axis" --model "$3" --effort high --batch 5 \
      --abstain-invalid-batch --out "$4/$axis-$1-$2"
  done
  python3.11 -B verify.py --cases "$d/cases.jsonl" \
    --left "$d/$1/proposals.jsonl" --right "$d/$2/proposals.jsonl" \
    --prose "$4/prose-$1-$2" --fidelity "$4/fidelity-$1-$2"
}
compare_pair direct fourth gpt-6.3-astra "$d"
compare_pair original fourth gpt-6.3-astra "$d"
compare_pair line fourth gpt-6.3-astra "$d"
compare_pair direct line gpt-6.3-astra "$d"
compare_pair direct fourth gpt-6.2-astra "$second"
for method in direct line fourth; do
  python3.11 -B fidelity.py --cases "$d/cases.jsonl" --batch 5 \
    --proposals "$d/$method/proposals.jsonl" --out "$d/audit-$method"
done
python3.11 -B accounting.py --root "$d"
python3.11 -B accounting.py --root "$second"
```

For private inspection use the [reader](READER.md), [coverage check](COVERAGE.md) and [trajectory](TRAJECTORY.md). [Verification](VERIFY.md) reconstructs the presentation keys and scores. [Accounting](ACCOUNTING.md) reconciles attempts and usage. Only exact saved requests replay deterministically. A fresh run can produce different edits, reviewer choices and costs.
