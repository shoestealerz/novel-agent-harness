"""Build the private revision corpus from the three registered EPUB editions."""

import argparse
import json
import re
import zlib
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

SPLITS = {
    "development": {"ri": range(1, 491), "ml": range(1595, 1631)},
    "validation": {"ri": range(491, 561), "ml": range(1631, 1643)},
    "sealed": {"ri": range(561, 701), "ml": range(1643, 1655)},
}

# Hash only the selected XHTML members, never the entire book.
EDITIONS = {
    "ri": "2200b7751978594fe88608ee4bb8ce94ac2e50c01b2927d0701e92390b4cf595",
    "ml_en": "a155fff7f892a76eb151506520a4c2aa0ebb62f50742e9d9afa308243520c055",
    "ml_zh": "64da2488806635da4dd3a597ed26e11e3eb752cc6baa79b4a29c47b4e5f33841",
}


class CorpusError(ValueError):
    """Only structural identifiers and errors may appear in the CLI log."""


def member_number(source, name):
    if source == "ri":
        match = re.fullmatch(r"OEBPS/Text/([0-9]{4})_Chapter_([0-9]+)_.*\.xhtml", name)
        if not match or not 1 <= int(match[1]) <= 700:
            return None
        if match[2] != str(int(match[1])):
            raise CorpusError(f"ri {match[1]}: conflicting member numbers")
        return int(match[1])

    if source == "ml_en":
        match = re.fullmatch(r"OEBPS/ch([0-9]{4})\.xhtml", name)
        if match and 1595 <= int(match[1]) <= 1654:
            return int(match[1])
        return None

    # The raw edition inserts an extra, differently numbered text at slot 48.
    # Keep the contiguous Chinese-numeral sequence and verify every heading.
    match = re.fullmatch(r"OEBPS/RawUpdate/chapter-([0-9]{4})\.xhtml", name)
    if not match or not 1 <= int(match[1]) <= 61:
        return None
    slot = int(match[1])
    if slot == 48:
        return None
    return 1594 + slot if slot < 48 else 1593 + slot


def chinese_heading(number):
    # This edition uses the full tens digit, including 一 in the teens.
    digits = "零一二三四五六七八九"
    hundreds, rest = divmod(number - 1000, 100)
    tens, ones = divmod(rest, 10)
    prefix = f"第一千{digits[hundreds]}百"
    if rest:
        prefix += digits[tens] + ("十" if tens else "")
    return prefix + (digits[ones] if ones else "") + "章"


def paragraphs(data, source, number):
    label = f"{source} {number}"
    try:
        text = data.decode("utf-8")
        if "<!ENTITY" in text:
            raise CorpusError(f"{label}: unsupported XML entity declaration")
        root = ElementTree.fromstring(text)
    except (UnicodeError, ElementTree.ParseError):
        raise CorpusError(f"{label}: invalid UTF-8 XHTML") from None

    body = root.find("{*}body")
    if body is None or len(body.findall("{*}h1")) != 1:
        raise CorpusError(f"{label}: expected one chapter heading")
    heading = "".join(body.find("{*}h1").itertext()).strip()
    if source == "ml_zh":
        matches = heading.startswith(chinese_heading(number))
    else:
        # Some polished chapters have a title without a number.
        match = re.match(r"Chapter\s+(\d+)\b", heading, re.IGNORECASE)
        matches = match[1] == str(number) if match else source == "ri" and bool(heading)
    if not matches:
        raise CorpusError(f"{label}: inconsistent chapter heading")

    if (body.text or "").strip() or any((child.tail or "").strip() for child in body):
        raise CorpusError(f"{label}: text outside a paragraph")
    result = []
    for child in body:
        tag = child.tag.split("}")[-1]
        if tag in {"h1", "nav"} or (tag == "div" and child.get("class") == "notes"):
            continue
        if tag != "p":
            raise CorpusError(f"{label}: unexpected block")
        for node in child.iter():
            if node is child:
                continue
            inline = node.tag.split("}")[-1]
            if inline == "br":
                node.text = "\n"
            elif inline not in {"em", "strong", "span", "i", "b"}:
                raise CorpusError(f"{label}: unexpected inline markup")
        value = "".join(child.itertext()).strip()
        if not value:
            raise CorpusError(f"{label}: empty paragraph")
        result.append(value)
    if not result:
        raise CorpusError(f"{label}: missing prose")
    return result


def read_edition(path, source, expected):
    chapters = {}
    digest = sha256()
    with ZipFile(path) as archive:
        members = {}
        for item in archive.infolist():
            number = member_number(source, item.filename)
            if number is None:
                continue
            if number in members:
                raise CorpusError(f"{source} {number}: duplicate chapter")
            members[number] = item

        numbers = range(1, 701) if source == "ri" else range(1595, 1655)
        for number in numbers:
            if number not in members:
                raise CorpusError(f"{source} {number}: missing chapter")
            member = members[number]
            if member.file_size > 64 * 1024:
                raise CorpusError(f"{source} {number}: oversized chapter")
            data = archive.read(member)
            digest.update(sha256(data).digest())
            chapters[number] = data
    if digest.hexdigest() != expected:
        raise CorpusError(f"{source}: selected chapters do not match the registered edition")
    return {number: paragraphs(data, source, number) for number, data in chapters.items()}


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def write_private(path, data):
    path.write_bytes(data)
    path.chmod(0o600)


def import_epubs(paths, output, editions=EDITIONS):
    if output.exists() or output.is_symlink():
        raise CorpusError("output must be a new directory")
    output = output.resolve()
    if any((parent / ".git").exists() for parent in output.parents):
        raise CorpusError("choose a private output directory outside Git")

    books = {}
    manifest = {"formatVersion": 1, "sources": {}, "splits": {}}
    for source, expected in editions.items():
        book = read_edition(paths[source], source, expected)
        books[source] = book
        manifest["sources"][source] = {
            "path": str(paths[source].resolve()),
            "selectedSha256": expected,
            "chapters": len(book),
            "paragraphs": sum(map(len, book.values())),
        }
    manifest["sources"]["ml_zh"]["excludedSlot"] = 48
    manifest["sources"]["ml_zh"]["alignmentReview"] = [1646]

    # A partial run must never be mistaken for a complete study dataset.
    with TemporaryDirectory(dir=output.parent) as staging:
        for split, ranges in SPLITS.items():
            data = bytearray()
            for corpus, numbers in ranges.items():
                for number in numbers:
                    row = {"corpus": corpus, "chapter": number, "split": split}
                    if corpus == "ri":
                        row["english"] = books["ri"][number]
                    else:
                        row["english"] = books["ml_en"][number]
                        row["chinese"] = books["ml_zh"][number]
                    data.extend(encode(row))
            filename = split + ".jsonl"
            write_private(Path(staging) / filename, data)
            manifest["splits"][split] = {
                "file": filename,
                "sha256": sha256(data).hexdigest(),
                "records": sum(map(len, ranges.values())),
                "ranges": {key: [nums.start, nums.stop - 1] for key, nums in ranges.items()},
            }
        write_private(Path(staging) / "manifest.json", encode(manifest))
        Path(staging).rename(output)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ri", type=Path, required=True, help="polished English EPUB")
    parser.add_argument("--ml-en", type=Path, required=True, help="edited English EPUB")
    parser.add_argument("--ml-zh", type=Path, required=True, help="Chinese raw EPUB")
    parser.add_argument("--out", type=Path, required=True, help="new directory outside Git")
    args = parser.parse_args()
    try:
        manifest = import_epubs(vars(args), args.out)
    except CorpusError as error:
        parser.error(str(error))
    except (BadZipFile, OSError, RuntimeError, UnicodeError, zlib.error):
        parser.error("cannot read the registered EPUBs or write the private output")
    for split, info in manifest["splits"].items():
        print(f"{split} {info['records']} chapters {info['sha256']}")


if __name__ == "__main__":
    main()
