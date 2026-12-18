"""Extract numbered early-edition chapter pairs into a private directory."""
import argparse
import re
import zlib
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile

import bootstrap
from corpus import CorpusError, xml
from protocol import compact, private_dir, save

ENGLISH = re.compile(r"OEBPS/Text/[0-9]{4}_Chapter_([1-9][0-9]*)_[^/]+\.xhtml")
CHINESE = re.compile(r"OEBPS/Text/[0-9]{4}_([1-9][0-9]*)_\.xhtml")
XHTML11 = re.compile(
    rb'\A((?:\xef\xbb\xbf)?(?:<\?xml\s+[^?]*\?>)?\s*)<!DOCTYPE html\s+PUBLIC\s+'
    rb'"-//W3C//DTD XHTML 1\.1//EN"\s+"http://www\.w3\.org/TR/xhtml11/DTD/xhtml11\.dtd"\s*>'
)
ZIP_ERRORS = (BadZipFile, EOFError, OSError, RuntimeError, ValueError, zlib.error)


def read_pair(english: Path, chinese: Path, chapter: int) -> dict:
    """Return both paragraph lists and member digests or raise a text-free ValueError."""
    rows, inventory = extract(english, chinese, chapter, chapter)
    item = inventory[0]
    if item["status"] != "ok":
        raise ValueError(item["status"])
    return {**rows[0], "en_sha256": item["en_sha256"], "zh_sha256": item["zh_sha256"]}


def extract(english, chinese, start, end):
    if type(start) is not int or type(end) is not int or not 1 <= start <= end:
        raise ValueError("Expected a positive inclusive chapter range")
    rows, inventory = [], []
    try:
        with ZipFile(english) as en, ZipFile(chinese) as zh:
            books = (
                ("en", "english", en, index(en, ENGLISH)),
                ("zh", "chinese", zh, index(zh, CHINESE)),
            )
            for chapter in range(start, end + 1):
                row = {"chapter": chapter}
                item = {"chapter": chapter}
                failures = []
                for code, field, book, entries in books:
                    try:
                        data = member(book, entries.get(str(chapter), []), chapter, code)
                        item[code + "_sha256"] = sha256(data).hexdigest()
                        row[field] = paragraphs(data, chapter, code)
                    except CorpusError as error:
                        failures.append(f"{code}_{error}")
                item["status"] = "+".join(failures) or "ok"
                inventory.append(item)
                if not failures:
                    rows.append(row)
    except ZIP_ERRORS:
        raise ValueError("Cannot read the paired archives") from None
    return rows, inventory


def index(book, pattern):
    # The slot in the raw filename drifts when chapters are missing.
    entries = {}
    for entry in book.infolist():
        match = pattern.fullmatch(entry.filename)
        if match:
            entries.setdefault(match[1], []).append(entry)
    return entries


def member(book, entries, chapter, code):
    if not entries:
        raise CorpusError("missing")
    if len(entries) != 1:
        raise CorpusError("ambiguous")
    entry = entries[0]
    if code == "en" and not entry.filename.startswith(f"OEBPS/Text/{chapter:04}_"):
        raise CorpusError("misnumbered")
    if entry.file_size > 256 * 1024:
        raise CorpusError("oversized")
    if entry.filename != entry.orig_filename or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
        raise CorpusError("unsupported")
    try:
        return book.read(entry)
    except ZIP_ERRORS:
        raise CorpusError("unreadable") from None


def paragraphs(data, chapter, code):
    try:
        # The edition declares XHTML 1.1. Remove that exact external reference
        # before the prior study's strict XML reader checks the document.
        root = xml(XHTML11.sub(rb"\1<!DOCTYPE html>", data, count=1))
    except CorpusError:
        raise CorpusError("xml") from None
    # Accept both plain and XHTML-wrapped fixtures. Never discard body tails.
    ns = "{http://www.w3.org/1999/xhtml}" if root.tag.startswith("{") else ""
    if root.tag != ns + "html" or (root.text or "").strip() or any((n.tail or "").strip() for n in root):
        raise CorpusError("markup")
    if len(root) == 2 and root[0].tag == ns + "head":
        allowed = {ns + tag for tag in ("title", "link", "meta", "style")}
        if (root[0].text or "").strip() or any(
            n.tag not in allowed or len(n) or (n.tail or "").strip() for n in root[0]
        ):
            raise CorpusError("markup")
    elif len(root) != 1:
        raise CorpusError("markup")
    body = root[-1]
    if body.tag != ns + "body" or len(body) < 2 or (body.text or "").strip():
        raise CorpusError("markup")
    if body[0].tag != ns + "h1" or len(body[0]):
        raise CorpusError("markup")
    title = (body[0].text or "").strip()
    prefix = f"第{chapter}章" if code == "zh" else f"Chapter {chapter}:"
    if not title.startswith(prefix):
        raise CorpusError("heading")

    if code == "zh":
        if any(n.tag != ns + "br" or len(n) or n.text for n in body[1:]):
            raise CorpusError("markup")
        lines = [n.tail.strip() for n in body if n.tail and n.tail.strip()]
        if len(lines) < 3 or lines[0] != title or lines[-1] != "(本章完)":
            raise CorpusError("boundaries")
        return lines[1:-1]

    if any((n.tail or "").strip() for n in body):
        raise CorpusError("markup")
    result = []
    inline = {ns + tag for tag in ("i", "em", "strong", "b")}
    for paragraph in body[1:]:
        if paragraph.tag != ns + "p":
            raise CorpusError("markup")
        lines = [paragraph.text or ""]
        for node in paragraph:
            if len(node):
                raise CorpusError("markup")
            if node.tag == ns + "br" and not node.text:
                lines.append("")
            elif node.tag in inline:
                lines[-1] += node.text or ""
            else:
                raise CorpusError("markup")
            lines[-1] += node.tail or ""
        value = "\n".join(line.strip() for line in lines)
        if not value.strip():
            raise CorpusError("empty")
        result.append(value)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("english", "chinese", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("start", "end"):
        parser.add_argument("--" + name, type=int, required=True)
    args = parser.parse_args(argv)
    try:
        rows, inventory = extract(args.english, args.chinese, args.start, args.end)
        folder = private_dir(args.out)
        audit = folder / "inventory.jsonl"
        chapters = folder / "chapters.jsonl"
        for path in (audit, chapters):
            if path.is_symlink() or path.exists() and (not path.is_file() or path.stat().st_mode & 0o077):
                raise ValueError("Expected private regular files")
        if chapters.exists() and not audit.exists():
            raise ValueError("Missing original inventory")
        # Reserve the exact inputs before publishing any prose. An interrupted
        # run can resume from that inventory using the same editions and range.
        save(audit, inventory)
        save(chapters, rows)
    except (OSError, RuntimeError, ValueError):
        parser.error("Check the chapter range, paired editions and private output directory")
    print(compact({"chapters": len(rows), "failed": len(inventory) - len(rows)}))


if __name__ == "__main__":
    main()
