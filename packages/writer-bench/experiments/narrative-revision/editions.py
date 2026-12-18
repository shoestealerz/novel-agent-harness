"""Read independent numbered chapter ranges without inferring translation pairs."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import stat
from zipfile import ZipFile

import bootstrap
import paired
from corpus import CorpusError
from protocol import compact, private_dir, save

FAILURES = frozenset({
    "missing", "ambiguous", "unsupported", "oversized", "unreadable", "xml",
    "heading", "markup", "boundaries", "empty", "misnumbered",
})


def numbers(start, end):
    if type(start) is not int or type(end) is not int or not 1 <= start <= end or end - start >= 120:
        raise ValueError("Expected an ordered inclusive range of one to 120 positive chapter numbers")
    return range(start, end + 1)


def extract(path, code, start, end):
    requested = numbers(start, end)
    if code not in ("en", "zh"):
        raise ValueError("Unknown edition")
    rows = []
    try:
        if not path.is_file():
            raise ValueError("Expected an EPUB file")
        with ZipFile(path) as book:
            index = paired.index(book, paired.ENGLISH if code == "en" else paired.CHINESE)
            for number in requested:
                entries = index.get(str(number), [])
                try:
                    if len(entries) == 1:
                        entry = entries[0]
                        # A regular ZIP member may have permissions but no Unix type bits.
                        kind = stat.S_IFMT(entry.external_attr >> 16)
                        if kind not in (0, stat.S_IFREG) or "\\" in entry.orig_filename or entry.flag_bits & 1:
                            raise CorpusError("unsupported")
                    raw = paired.member(book, entries, number, code)
                    lines = paired.paragraphs(raw, number, code)
                except CorpusError as error:
                    status = str(error) if str(error) in FAILURES else "unsupported"
                    rows.append(dict(chapter=number, status=status))
                    continue
                rows.append(dict(chapter=number, status="ok", sha256=sha256(raw).hexdigest(), paragraphs=lines))
    except paired.ZIP_ERRORS:
        raise ValueError("Cannot read the requested edition") from None
    return rows


def run(args):
    # Check both ranges before opening either book.
    numbers(args.en_start, args.en_end)
    numbers(args.zh_start, args.zh_end)
    records = {
        "english": extract(args.english, "en", args.en_start, args.en_end),
        "chinese": extract(args.chinese, "zh", args.zh_start, args.zh_end),
    }
    if args.out.expanduser().is_symlink():
        raise ValueError("Use an unlinked private output directory")
    root = private_dir(args.out)
    if root.stat().st_uid != os.getuid():
        raise ValueError("Expected a user-owned directory")
    counts = {}
    pending = []
    for name, rows in records.items():
        path = root / (name + ".jsonl")
        if path.exists() or path.is_symlink():
            info = path.lstat()
            if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid()
                    or info.st_nlink != 1):
                raise ValueError("Expected an unlinked private record")
            # Verify all existing records before filling any missing file on resume.
            save(path, rows)
        else:
            pending.append((path, rows))
        count = sum(row["status"] == "ok" for row in rows)
        counts[name] = {"ok": count, "failed": len(rows) - count}
    for path, rows in pending:
        save(path, rows)
    return counts


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Check both editions, positive ranges of at most 120 chapters and private output")


def main(argv=None):
    cli = Parser(prog="editions.py", description=__doc__)
    for flag in ("english", "chinese", "out"):
        cli.add_argument("--" + flag, type=Path, required=True)
    for flag in ("en-start", "en-end", "zh-start", "zh-end"):
        cli.add_argument("--" + flag, type=int, required=True)
    try:
        print(compact(run(cli.parse_args(argv))))
    except (ValueError, OSError, RuntimeError):
        cli.error("")


if __name__ == "__main__":
    main()
