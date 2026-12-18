# Read, compare and export a private copy

Open the local review HTML file in a modern browser with JavaScript enabled. It is self-contained and contains the manuscript, the Chinese source, all three readings, the available checks and optional proposals. Keep it as private as the book. It makes no network requests. You can test the interface on synthetic data with `python3.11 -B -m unittest test_desk`.

**The starting copy uses the proposal for every paragraph.** No missing passages are inserted by default. The number chosen counts individual paragraph choices made in the current review. Untouched paragraphs retain the proposed wording. A checked box next to a potential omission includes that specific translation at the indicated position. Check its neighbors again if you change their wording.

1. In **Compare**, switch between the supplied English and the six-stage control. The other side shows the proposed wording. If the chosen reference matches the proposal, the remaining distinct version is shown. The selected paragraph is labeled *In copy*. Repeated versions with the same text share a choice.
2. Inspect the Chinese in each passage. Partial alignments can include a neighboring clause. Warnings are prompts for a closer look. The footer lists which optional checks ran. Unflagged text can still contain errors.
3. Pick the wording you want. Use the arrows or Alt + Left and Alt + Right to move between passages. **Read** follows your current selections. A passage number in the margin returns to the comparison. Undo restores the prior selection. Reset returns to the initial proposal.
4. **Export English** downloads a new UTF-8 text file. It reuses original whitespace, paragraph breaks and the byte-order mark, if any. An optional extra paragraph uses the first original line separator between paragraphs, or two line feeds when none exists. Review neighboring lines for agreement when mixing variants.
5. **Save choices** downloads a small JSON record with a review digest and the selected indices and roles. **Load choices** accepts only the matching review. On a phone, open **Choices** for these actions. No decisions persist in the page after a reload. Browser downloads inherit the permissions of your download location.

The Python API takes the output of [review_data.build](REVIEW-DATA.md). Use `desk.publish(path, data)` for a new private file. Replaying the same file is allowed only when its bytes match. If you change the input or the checks, choose a fresh output location.
