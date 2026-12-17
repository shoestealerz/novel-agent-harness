# Protect shared terminology during a correction

[P7l](DESIGN.md) builds on the selective English draft. Each passage receives a fresh source check. The editor sees the working translation, the prior English, the aligned Chinese passage and two paragraphs of context on each side where available. It can replace particular working paragraphs with a Chinese cue or leave them untouched.

From the study directory, after [preparing the cases](DEVELOPMENT.md) and setting the [model environment](INFERENCE.md), run the following.

```sh
python3.11 -B economy.py --cases "$d/cases.jsonl" --out "$d/economy"
python3.11 -B anchored.py --cases "$d/cases.jsonl" \
  --economy "$d/economy/proposals.jsonl" --out "$d/anchored"
```

The second pass extracts multiword capitalized phrases in the working draft. It removes a small set of common sentence starters and keeps phrases also present verbatim in the corresponding original paragraph. It adds exact glossary agreements when available. A suggestion that loses one of these expressions stays in the private `withheld` list. The reading copy retains the working paragraph. `protected` records local paragraph numbers. `evidence` and `withheld` use chapter paragraph numbers. Missing or unsupported Chinese evidence withholds just that replacement, including when a quoted phrase differs only by punctuation. Duplicate or invalid paragraph addresses, empty replacements and broken paragraph layouts invalidate the passage. Compare the final text against both the supplied draft and the intermediate working version.

This guard checks presence, not who does what. It can protect an existing error, miss lowercase expressions, tolerate changed occurrence counts or withhold an improvement involving a pronoun. A literal source cue establishes only that the phrase exists. Inspect the relationship between each proposed change and the Chinese. Review the combined cost of both passes.
