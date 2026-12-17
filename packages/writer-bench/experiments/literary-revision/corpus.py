"""Import the registered bilingual EPUB chapters into a new private directory."""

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
    "development": range(1567, 1577),
    "qualification": range(1577, 1583),
    "final": range(1583, 1595),
}
CHAPTERS = range(1567, 1595)
EDITIONS = {
    "english": "ac013c832aa199d6a950875ae24ef9402b37d11f65c1df3e02730745511d43d4",
    "chinese": "bec3954c675ecad306980b531863392658a4cfe1644fe290d937b80b9c886dd0",
}


class CorpusError(ValueError):
    """Use only structural diagnostics, never text from the archive."""


def read_member(archive, name):
    if name not in archive.namelist():
        raise CorpusError("missing EPUB member")
    member = archive.getinfo(name)
    if member.file_size > 256 * 1024:
        raise CorpusError("oversized EPUB member")
    return archive.read(member)


def xml(data):
    try:
        text = data.decode("utf-8")
        if "<!ENTITY" in text or "<!DOCTYPE" in text.replace("<!DOCTYPE html>", ""):
            raise CorpusError("unsupported XML declaration")
        return ElementTree.fromstring(text)
    except (UnicodeError, ElementTree.ParseError):
        raise CorpusError("invalid UTF-8 XML") from None


def selected(archive, language):
    names = archive.namelist()
    if len(set(names)) != len(names):
        raise CorpusError("duplicate EPUB member")
    container = xml(read_member(archive, "META-INF/container.xml"))
    roots = container.findall("./{*}rootfiles/{*}rootfile")
    package = "EPUB/content.opf" if language == "english" else "EPUB/book.opf"
    if len(roots) != 1 or roots[0].get("full-path") != package:
        raise CorpusError("unexpected EPUB package")

    book = xml(read_member(archive, package))
    items = book.findall("./{*}manifest/{*}item")
    paths = {item.get("id"): item.get("href") for item in items}
    refs = book.findall("./{*}spine/{*}itemref")
    if None in paths or len(paths) != len(items) or len(refs) < len(CHAPTERS):
        raise CorpusError("invalid manifest or incomplete spine")

    # Only open registered members, even if the package points elsewhere.
    for slot, number in enumerate(CHAPTERS, 1):
        href = f"text/ch{slot:03}.xhtml" if language == "english" else f"chapter-{number}.xhtml"
        if paths.get(refs[slot - 1].get("idref")) != href:
            raise CorpusError(f"{language} {number} out of spine order")
        yield number, read_member(archive, "EPUB/" + href)


def heading(language, number):
    if language == "english":
        return rf"Chapter\s+{number}\b"
    tens, ones = divmod(number % 100, 10)
    digits = "零一二三四五六七八九"
    return f"第一千五百{digits[tens]}十{digits[ones] if ones else ''}章"


def paragraphs(data, language, number):
    body = xml(data).find("{*}body")
    label = f"{language} {number}"
    headings = [] if body is None else body.findall(".//{*}h1")
    if len(headings) != 1 or not re.match(heading(language, number), "".join(headings[0].itertext()).strip()):
        raise CorpusError(f"{label} missing or mismatched heading")

    result, breaks = [], []
    for block in body.iter():
        tag = block.tag.split("}")[-1]
        if tag in {"body", "section", "blockquote"}:
            if (block.text or "").strip() or any((node.tail or "").strip() for node in block):
                raise CorpusError(f"{label} text outside paragraph")
            if any(node.tag.split("}")[-1] not in {"section", "blockquote", "p", "h1", "hr"} for node in block):
                raise CorpusError(f"{label} unsupported block")
        elif tag == "hr":
            if len(block) or block.text:
                raise CorpusError(f"{label} malformed break")
            breaks.append(len(result))
        elif tag == "h1" and len(block):
            raise CorpusError(f"{label} unexpected markup in heading")
        elif tag == "p":
            for node in block:
                if len(node):
                    raise CorpusError(f"{label} nested inline markup")
                inline = node.tag.split("}")[-1]
                if inline == "br" and not node.text:
                    # Pandoc emits a formatting newline after each hard line break.
                    node.text = "\n"
                    node.tail = (node.tail or "").lstrip()
                elif inline != "em":
                    raise CorpusError(f"{label} unsupported inline markup")
            value = "".join(block.itertext()).strip()
            if not value:
                raise CorpusError(f"{label} empty paragraph")
            result.append(value)
    if not result:
        raise CorpusError(f"{label} missing prose")
    return result, breaks


def read_edition(path, language, expected):
    with ZipFile(path) as archive:
        chapters = dict(selected(archive, language))
    digest = sha256(b"".join(sha256(data).digest() for data in chapters.values())).hexdigest()
    if digest != expected:
        raise CorpusError(f"{language} chapters differ from the registered edition")
    book = {}
    source = {"selectedSha256": digest, "chapters": []}
    for number, data in chapters.items():
        book[number], breaks = paragraphs(data, language, number)
        source["chapters"].append({
            "chapter": number,
            "sha256": sha256(data).hexdigest(),
            "paragraphs": len(book[number]),
            "breaksAfter": breaks,
        })
    return book, source


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def write_private(path, data):
    path.write_bytes(data)
    path.chmod(0o600)


def import_epubs(english, chinese, output, editions=EDITIONS):
    if output.exists() or output.is_symlink():
        raise CorpusError("output must be a new directory")
    output = output.resolve()
    if any((parent / ".git").exists() for parent in output.parents):
        raise CorpusError("choose a private directory outside Git")

    manifest = {"formatVersion": 1, "sources": {}, "splits": {}}
    books = {}
    for language, path in (("english", english), ("chinese", chinese)):
        books[language], manifest["sources"][language] = read_edition(path, language, editions[language])

    with TemporaryDirectory(dir=output.parent) as staging:
        for split, numbers in SPLITS.items():
            data = b"".join(encode({
                "chapter": number,
                "split": split,
                "english": books["english"][number],
                "chinese": books["chinese"][number],
            }) for number in numbers)
            name = split + ".jsonl"
            write_private(Path(staging) / name, data)
            manifest["splits"][split] = {
                "file": name,
                "sha256": sha256(data).hexdigest(),
                "records": len(numbers),
                "range": [numbers[0], numbers[-1]],
            }
        write_private(Path(staging) / "manifest.json", encode(manifest))
        Path(staging).rename(output)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--english", type=Path, required=True)
    parser.add_argument("--chinese", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = import_epubs(args.english, args.chinese, args.out)
    except CorpusError as error:
        parser.error(str(error))
    except (BadZipFile, OSError, RuntimeError, ValueError, zlib.error):
        parser.error("failed to read EPUBs or write the private corpus")
    for split, info in manifest["splits"].items():
        print(f"{split} {info['records']} chapters {info['sha256']}")


if __name__ == "__main__":
    main()
