"""Align one complete bilingual chapter for a private revision workflow."""
import argparse
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import stat

import bootstrap
import cases
import chapter
import reader
import revise
from inference import InferenceError, _check, _decode, _private, run_model
from protocol import compact, digest, match, options, private_dir, save, trials


class IntakeError(RuntimeError):
    """Safe operator guidance without private paths, identifiers or text."""


def inputs(args):
    previous = getattr(args, "previous_input", None), getattr(args, "previous_source", None)
    if (previous[0] is None) != (previous[1] is None):
        raise IntakeError("Supply both preceding chapter files or neither.")
    pairs = [("previous_", *previous)] if previous[0] is not None else []
    pairs.append(("", args.input, args.source))
    chapters, hashes, seen = [], {}, set()
    for number, (prefix, english, chinese) in enumerate(pairs, 1):
        row = {"chapter": number}
        for path, name, field in ((english, "input", "english"), (chinese, "source", "chinese")):
            info = path.stat()
            identity = (info.st_dev, info.st_ino)
            if not stat.S_ISREG(info.st_mode) or identity in seen:
                raise IntakeError("Provide a separate regular file for each chapter and language.")
            seen.add(identity)
            text, lines, _ = chapter.layout(path)
            if field == "chinese" and sum(map(len, lines)) > 40_000:
                raise IntakeError("A Chinese chapter exceeds 40,000 text characters.")
            # layout decodes the original bytes as UTF-8, preserving BOM and line endings.
            hashes[prefix + name] = sha256(text.encode("utf-8")).hexdigest()
            row[field] = lines
        chapters.append(row)
    return chapters, hashes


def check_tree(root):
    _private(root.lstat())
    for path in root.rglob("*"):
        info = path.lstat()
        if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode) and info.st_nlink == 1):
            raise IntakeError("Use a private output directory without links or special files.")
        if path.relative_to(root).parts[0] in ("alignment", "intake.json", "chapters.jsonl", "cases.jsonl"):
            _private(info)


def review(groups, source, answer, folder):
    try:
        _check(cases.SCHEMA, answer)
        matches = match(groups, answer["matches"])
    except (InferenceError, ValueError):
        matches = [None] * len(groups)
    aligned, rejected, reasons = [], set(), []
    coverage = [0] * len(source)
    previous = (0, 0)
    for group, record in zip(groups, matches, strict=True):
        reason = None
        if record is None:
            reason = "Missing, duplicate, foreign or malformed alignment records"
        elif record["confidence"] == "uncertain":
            reason = "Uncertain source correspondence"
        elif not 1 <= record["first"] <= record["last"] <= len(source):
            reason = "Invalid Chinese paragraph range"
        elif record["first"] < previous[0] or record["last"] < previous[1]:
            reason = "Chinese paragraph range moves backwards"
        else:
            try:
                aligned.append(cases.align(group, source, record, []))
            except ValueError:
                reason = "A literal endpoint cue is absent from its Chinese paragraph"
        if reason:
            rejected.add(group["id"])
            reasons.append(dict(first=group["start"], last=group["start"] + len(group["english"]) - 1,
                                reason=reason))
            continue
        previous = record["first"], record["last"]
        for i in range(previous[0] - 1, previous[1]):
            coverage[i] += 1

    duplicated = [n for n, count in enumerate(coverage, 1) if count > 1]
    uncovered = [n for n, count in enumerate(coverage, 1) if count == 0]
    counts = dict(windows=len(groups), english_paragraphs=sum(len(g["english"]) for g in groups),
                  chinese_paragraphs=len(source), partial_alignments=sum(
                      c["alignment"]["confidence"] == "partial" for c in aligned),
                  duplicated=len(duplicated), uncovered=len(uncovered), rejected=len(rejected))
    save(folder / "coverage.json", [dict(counts=counts, duplicated=duplicated, uncovered=uncovered,
                                         rejections=reasons)])
    page = revise._alignment_page(groups, source, matches, rejected)
    details = (
        f'<h2>Coverage of accepted ranges</h2><p>{counts["partial_alignments"]} partial alignments, '
        f'{len(duplicated)} Chinese paragraphs covered more than once and {len(uncovered)} uncovered. '
        'Review the boundaries before using any proposed edits.</p>'
    )
    for label, numbers in (("Repeated", duplicated), ("Uncovered", uncovered)):
        if numbers:
            details += f'<p>{label} Chinese paragraphs include {", ".join(map(str, numbers))}.</p>'
    for row in reasons:
        details += f'<p>Rejected English {reader.span(row["first"], row["last"])}. {row["reason"]}.</p>'
    page = page.replace("<h2>Chinese source</h2>", details + "<h2>Chinese source</h2>", 1)
    revise._publish(folder / "review.html", lambda path: reader.publish(path, page))
    print(compact(counts))
    if rejected:
        raise IntakeError("Alignment rejected. Inspect alignment/review.html and alignment/coverage.json.")
    return aligned


def prepare(args, runner=None):
    """Return the original chapter arrays and verified cases for the current chapter only."""
    try:
        if args.workers < 1 or not 0 <= args.retry_failed <= 4:
            raise IntakeError("Expected positive workers and a retry limit from zero through four.")
        chapters, hashes = inputs(args)
        if args.out.expanduser().is_symlink():
            raise IntakeError("Use a private directory without links.")
        root = private_dir(args.out)
        fd = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            check_tree(root)
            manifest = root / "intake.json"
            if any(root.iterdir()) and not manifest.is_file():
                raise IntakeError("Use an empty private directory or resume a matching intake.")
            try:
                save(manifest, [dict(version=1, **hashes, model=args.model, effort=args.effort)])
            except ValueError:
                raise IntakeError("Input bytes or model settings changed. Restore them or use a new directory.") from None
            save(root / "chapters.jsonl", chapters)
            aligned = align(chapters[-1], root, args, runner)
            if inputs(args)[1] != hashes:
                raise IntakeError("Input changed during alignment. Restore the original files before resuming.")
            save(root / "cases.jsonl", aligned)
            return chapters, aligned
        finally:
            os.close(fd)
    except IntakeError:
        raise
    except (OSError, ValueError, TypeError, RuntimeError, KeyError, AttributeError):
        raise IntakeError("Check UTF-8 files, private output permissions and saved alignment records.") from None


def align(current, root, args, runner):
    groups = cases.pick(current, full=True)
    cursor = 0
    for group in groups:
        end = cursor + len(group["english"])
        if group["start"] != cursor + 1 or group["english"] != current["english"][cursor:end]:
            raise IntakeError("Invalid English passage order.")
        cursor = end
    if cursor != len(current["english"]):
        raise IntakeError("Incomplete English coverage.")

    folder = private_dir(root / "alignment")
    stage = argparse.Namespace(**{**vars(args), "out": folder})
    final = [folder / name for name in ("usage.json", "response.json", "coverage.json", "review.html")]
    final.append(root / "cases.jsonl")

    def guarded(prompt, schema, out, **kwargs):
        receipt = out / "receipt.json"
        # A supplied runner may provide no CLI receipt. Keep its own response
        # separately so it cannot masquerade as a signed-in model invocation.
        external = folder / f"external-{out.name}.json"
        if external.exists():
            record = _decode(external.read_bytes())
            if (runner is None or receipt.exists() or record.pop("sha256") != digest(record)
                    or record["request"] != digest([prompt, schema, kwargs])):
                raise IntakeError("External alignment record mismatch.")
            return dict(record["result"], cached=True)
        if receipt.is_file():
            return run_model(prompt, schema, out, **kwargs)
        if out.exists() or any(path.exists() for path in final):
            raise IntakeError("Missing receipt after alignment.")
        result = (runner or run_model)(prompt, schema, out, **kwargs)
        if runner is not None and not receipt.exists():
            record = dict(request=digest([prompt, schema, kwargs]), result=result)
            save(external, [dict(record, sha256=digest(record))])
        return result

    try:
        answer, = trials(stage, [cases.job(current["chinese"], groups)], guarded)
    except RuntimeError:
        raise IntakeError("Alignment stopped. Preserve alignment/calls and inspect the private receipts.") from None
    check_tree(root)
    save(folder / "response.json", [answer])
    return review(groups, current["chinese"], answer, folder)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check the chapter files, output path and alignment options.")


def main():
    cli = options(Parser(prog="intake.py", description=__doc__))
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--source", type=Path, required=True)
    cli.add_argument("--previous-input", type=Path)
    cli.add_argument("--previous-source", type=Path)
    try:
        prepare(cli.parse_args())
    except IntakeError as error:
        cli.exit(2, f"intake.py: {error}\n")


if __name__ == "__main__":
    main()
