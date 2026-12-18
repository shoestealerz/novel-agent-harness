# A private reading panel

[D8d](DESIGN.md#independent-readings-and-tests-beyond-isolated-comparisons) lets a person compare two English translations before looking at the aligned Chinese. The panel runs entirely offline. It makes no model calls, recruits nobody and sends nothing. Human choices stay separate from the automated evaluations.

## Prepare a draw

Use Python 3.11 from this directory. Start with [aligned cases and chapters](INTAKE.md) and two complete [proposal files](PIPELINE.md) for those cases. The two proposals must have distinct method names. Set `study`, `left`, `right` and `draw` to private paths outside Git. Choose a new empty directory for each independent draw.

```sh
umask 077
python3.11 -B panel.py --cases "$study/cases.jsonl" --chapters "$study/chapters.jsonl" \
  --left "$left/proposals.jsonl" --right "$right/proposals.jsonl" --out "$draw"
```

The input files and their immediate directories must be owner-only. The command validates the chapter locations, alignment, proposal labels, IDs, paragraph layout, status and change counts. A fresh secret determines the reading order, anonymous identifiers and which translation appears as A for each passage. Side assignment and passage order use separate random draws. Small samples can be unbalanced.

- `panel.html` is the entire reader-facing page. Open it directly from disk in a trusted browser. Keep this file private. It contains the English readings and Chinese passages in full.
- `bindings.json` is the organizer’s private record. Keep it away from the reader. It contains the secret, assignment key and input and page bindings. Preserve the two input versions in their original left and right order.

The printed counts are all cases (`n`), different readings (`pairs`) and exactly matching readings (`identical`). Matching pairs get an automatic identity on both questions and never appear in the reader’s queue. Repeating the command with the same files and code verifies the existing draw. Changed or incomplete records stop the command. Keep the original program version and study files to check answers later.

## Read and save

1. Read both versions as English fiction. Consider the speakers, rhythm and movement of the scene. Choose A, B, **Tie** for no meaningful preference or **Skip** if there is too little evidence.
2. Choose **Show Chinese**. Compare the readings with the source, including who acts, what happens and what remains open to interpretation. Answer independently. A and B stay in the same positions for both questions in this passage.
3. Continue to the next unfinished passage. Use the arrows or passage selector to revisit another pair. Tab moves between controls. Arrow keys move within a choice group. A keyboard shortcut button before the text moves focus to the choices.
4. Use **Save ballot** at any time. Choose a private folder for the download and confirm the file was saved before closing the tab. To continue, reopen this same page, choose **Resume** and select the saved JSON file. Progress lives in the tab until downloaded. The page uses no browser storage.
5. Finish both questions for every displayed passage, using Skip where needed. Download the final ballot. If all pairs are identical, download the empty ballot.

The JSON contains only a format version, an opaque binding and ordered votes with anonymous IDs. Each `prose` and `meaning` choice is `A`, `B`, `tie`, `skip` or an unfinished `null`. There are no excerpts, notes, method names, scores or reader names. The file still records individual decisions. Keep it and the page local.

## Count one complete ballot

Browsers control download permissions. Save the file in an owner-only directory outside Git. Set `ballot` to the exact final download path and restrict that file to its owner before checking it.

```sh
chmod 600 "$ballot"
python3.11 -B panel.py --cases "$study/cases.jsonl" --chapters "$study/chapters.jsonl" \
  --left "$left/proposals.jsonl" --right "$right/proposals.jsonl" --out "$draw" \
  --ballot "$ballot"
```

The verifier reconstructs the original page and key, requires every displayed pair exactly once in the saved order, and rejects partial, foreign or malformed ballots. It prints additional counts for `prose` and `meaning`. Each axis totals `n` across `left`, `right`, `tie`, `skip` and `identical`. Left and right follow the command inputs. The verifier writes no new files. A repeated verification counts the same ballot again in isolation.

## What blinding can and cannot establish

A reader may recognize a translation. Position, prior familiarity and the limited passage context can affect preferences. The page hides Chinese only in its reading interface. Inspecting the file can reveal it. A reader may revise an English choice after seeing the source. The ballot records the latest choices without an edit history. It cannot prove who answered, prevent manual changes or guarantee an independent first impression. Keep the key private and interpret these results as one reader’s judgments on these passages.

Run `python3.11 -B -m unittest test_panel` for synthetic offline checks.
