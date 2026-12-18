# Review optional continuity repairs

[D8u](DESIGN.md#when-the-fault-lies-at-the-other-end) adds a companion to the [chapter desk](DESK.md). It lets you compare one paragraph at a time, read your selections together and export a separate English copy. **Every repair starts off.** Neither the proposal nor the original desk changes.

Open the companion HTML file locally in a modern browser. It contains the chapter, Chinese source, alternative readings and private review notes. Keep it and its downloads outside Git in an owner-only folder. The page uses no network resources or browser storage.

## Choose a starting copy

The default is the proposal throughout, with no optional insertions. To carry over earlier work, use **Save choices** in the matching continuity review and **Load desk choices** in the companion. Choose the desk’s version-1 JSON file. A review with different flags can have different choices for the same chapter and will have a different digest.

The import checks the exact review digest, paragraph count, available roles and insertion count. An unchanged paragraph must have a null choice. Every insertion flag must be a boolean. An invalid file leaves the current copy intact. A successful import carries over paragraph choices and selected insertions and turns all repair switches off.

## Compare and read

1. Select a paragraph in the sidebar or the narrow-screen menu. The arrows and Alt + Left or Alt + Right move between repairs.
2. Read the reference locations and explanation. Compare **Proposal** with the **Six-stage alternative** or **Targeted repair**. Toggle **Word changes** to read the sentences without marks. Use **Chinese context** to inspect the full aligned passage. A partial match may extend beyond that passage.
3. Look for **In copy**. A different loaded choice appears beneath the two versions. If it already matches the repair, the switch stays off and disabled. Otherwise **Use repair** replaces only this paragraph. Turning it off restores the starting wording.
4. **Read in context** jumps to the paragraph in the running text. **Read** starts at the beginning. Check the other end of the connection and any nearby insertions. Different choices elsewhere may change the effect of a repair.
5. **Reset repairs** turns off all overrides while keeping the starting copy. **Unload choices** returns to the proposal with no overrides or insertions. **Undo** reverses a switch, reset, import or unload. Changes last only in this tab.
6. **Export English** requests a new UTF-8 file named `continuity-copy.txt`. It preserves the original separators, including indentation, line endings and any initial byte order mark. Imported insertions use the desk’s first interior line separator, falling back to two line feeds. The browser controls the download folder and file permissions.

An empty comparison means no verified alternatives were supplied. It does not rule out unresolved problems. The full chapter remains readable and exportable.

## Build the page

```python
import repairs_page

html = repairs_page.render(data, fixes)
repairs_page.publish(path, data, fixes)
```

Pass the exact validated desk payload including its continuity flags. The page binds to that payload independently of the repair list. Supply up to eight changes in strictly increasing English paragraph order. Each has a one-based `number`, `origin` of `control` or `patch`, full replacement `text`, a short `reason` and a separate `connection` identifying the reference locations.

The renderer checks the shape, paragraph layout and control wording. The caller must verify the evidence supporting each repair before supplying it. Text stays inert when displayed, including markup and template markers. Use an unused private HTML path. Publishing identical bytes again is safe. A different page requires a new path.

Run `python3.11 -B -m unittest test_repairs_page` and `node --check repairs.js` for synthetic checks. For a browser exercise, [the test module](test_repairs_page.py) supplies `data, fixes = sample()` and a matching `choices(data)` dictionary. Try the same data with an empty repair list as well.
