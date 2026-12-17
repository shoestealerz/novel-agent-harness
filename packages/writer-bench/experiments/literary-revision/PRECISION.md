# Source corrections after the line edit

[P7av](DESIGN.md) uses the first two stages of the line workflow. The final editor can propose a short correction when a reader would otherwise misunderstand a specific fact. It sees the same material as [refine](REFINE.md) with a narrower brief. It cannot see the reviews, the other span proposals or the test labels. The [span checks](SPLICE.md) hold unsupported changes. This stage also requires a Unicode letter or number in the exact source cue. A matching cue can still support an incorrect interpretation.

From this directory use Python 3.11 or newer. Set the paths to private inputs and a fresh output directory. The signed-in Codex service processes both languages remotely.

```sh
python3.11 -B precision.py --cases "$cases" --line "$line/proposals.jsonl" --out "$out"
python3.11 -B -m unittest test_precision test_splice
```

Inspect retained wording, proposed changes and held corrections together. A no-change decision can leave earlier errors in place. Keep the original and examine the entire chapter before accepting any revision.
