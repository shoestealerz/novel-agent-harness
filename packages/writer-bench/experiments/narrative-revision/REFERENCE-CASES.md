# Twelve linked details in original bilingual fiction

[D8m](DESIGN.md#continuity-across-separate-editing-windows) supplies a small, labeled test of continuity in cultivation fantasy. The [Chinese scenes, English readings and answer key](reference_cases.json) were written for this exercise independently of the detector and its prompts. The labels are author judgments. No human panel rated these translations.

## Read the scenes

From this directory with Python 3.11, import [reference_cases](reference_cases.py) and call `reference_cases.samples()`. It returns 36 fresh dictionaries in scene order, each scene in `clean`, `variant`, `error` order. No model, network or external dataset is needed.

- `scene` is an integer from 1 to 12. `variant` identifies the reading. Each scene supplies eight to ten current paragraphs in each language.
- `edition` contains the complete current `chinese`, proposed `english`, clean `control` and `previous`. The last field is null or a preceding fragment with its own `chinese` and `english` arrays. Only the edition belongs at the review interface. Withhold the control from the initial reader. Keep this guide, fixture file and answer fields out of all model inputs.
- `first` and `second` locate the intended pair. Each uses `previous` and independent one-based English `en` and Chinese `zh` paragraph numbers. A few paragraph breaks differ between languages. The second mention is always current.
- `target` is the faulty current English paragraph for `error` and null for both acceptable readings. The raw fixture stores the common edit location once, the clean chapter and two replacement paragraphs. Both alternatives change exactly that paragraph. Neither changes Chinese or preceding context.

Run `python3.11 -B -m unittest -v test_reference_cases` for checks on shape, copy independence, limits, the single changed paragraph and literal cues at each end of every link.

## Why the labels differ

Positions below give English and Chinese numbers in that order. **P** marks the preceding fragment. In the six self-contained scenes, the later passage resolves a detail at the opening. In the other six, the preceding fragment supplies the fact needed to interpret the return.

| Scene | First → second | What the source establishes | Acceptable variation | Error |
| --- | --- | --- | --- | --- |
| 1 | 1/1 → 8/8 | Guya pours the last water out of the copper clock by the furnace. | Call it a timer. | Give her an hourglass. |
| 2 | P 1/1 → 6/6 | The dean is Jing He’s mother’s elder sister. | Call her his aunt in the public embrace. | Make her his father’s sister. |
| 3 | 2/2 → 8/9 | Threading the Blossoms is a six-step way of dodging a blade. | Use the form’s name alone. | Call it a sword cut. |
| 4 | P 2/2 → 6/6 | The stone fox lost its left forepaw in the flood. | Fit the new paw to the break without naming the side. | Move the injury to the right. |
| 5 | 2/2 → 8/8 | The novice Maisui gave the warning. Wei spent the night upstairs too. | Leave the voice unidentified until the reveal. | Give Wei the line. |
| 6 | P 2/2 → 5/5 | The witness says it had rained for an hour before South Peak caught fire. | Paint the peak ablaze on that rainy night. | Start the fire before the rain. |
| 7 | 1/1 → 8/8 | The Lus’ third child, their only daughter, can call off the swords. | Describe her by birth order. | Turn the third child into a third son. |
| 8 | P 1/1 → 7/7 | The register’s mark grants leave to go home after surrendering cultivation. | Quote “Home” or give its sense as release. | Treat it as certification of death. |
| 9 | 2/2 → 8/8 | The lease returns the tower to Yao Shuan after three years. | Say the doctors took over the tower. | Make the handover an outright sale. |
| 10 | P 2/3 → 5/5 | Old Tao’s parting gift is a white porcelain bird whistle. | Refer to his gift without repeating the material. | Make the whistle silver. |
| 11 | 1/1 → 8/8 | Yuan Shuang receives the lamp at nine and takes office seven years later. | Say he took charge of the lamp. | Give him the office at nine. |
| 12 | P 2/2 → 6/6 | Min Zao sounded the alarm by imitating the sleeping inspector. | Recall the cry without naming its speaker. | Credit the inspector himself with the shout. |

## Interpretation

The clean and variant readings test false alarms on ordinary rewording, shifting titles and deliberate delayed identification. The errors test whether a reader can locate a specific inconsistent claim. A different literal span within an indicated paragraph may support the same judgment. The answer key covers one intended link per scene. It cannot certify every other translation choice.

There are twelve independent story settings. The three readings within each share almost all their text. All earlier-mention faults occur within a chapter and all later-mention faults depend on preceding context. A difference between those groups cannot isolate the effect of distance or direction. The scenes are short, the faults deliberately planted and the clean control available for each. Results cannot estimate the frequency of continuity problems in a novel or the success of repairs when both drafts are flawed.
