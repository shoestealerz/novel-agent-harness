"""Replay the private, independently aligned early-chapter transfer sample."""
import argparse
import re
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from cases import align
from protocol import compact, digest, load, save

ANNOTATIONS = "963a43922c437cb5275ab52a1210a1f46fb278d57cbfefe9b1a28ccc048afe49"


def read_chapter(book, chapter, chinese, expected):
    # In the raw edition the zero-based filename slot precedes the chapter number.
    name = (rf"OEBPS/Text/{chapter - 1:04}_{chapter}_\.xhtml" if chinese else
            rf"OEBPS/Text/{chapter:04}_Chapter_{chapter}_[^/]+\.xhtml")
    matches = [item for item in book.infolist() if re.fullmatch(name, item.filename)]
    if len(matches) != 1 or matches[0].file_size > 256 * 1024:
        raise ValueError("Missing, ambiguous or oversized chapter")
    data = book.read(matches[0])
    if sha256(data).hexdigest() != expected:
        raise ValueError("Chapter digest differs from the annotated edition")

    text = data.decode("utf-8")
    if "<!ENTITY" in text:
        raise ValueError("Unexpected XML declaration")
    body = ElementTree.fromstring(text).find("{*}body")
    if body is None or len(body) < 2 or body[0].tag.split("}")[-1] != "h1":
        raise ValueError("Missing chapter heading")
    title = "".join(body[0].itertext()).strip()
    prefix = f"第{chapter}章" if chinese else f"Chapter {chapter}:"
    if not title.startswith(prefix):
        raise ValueError("Mismatched chapter number")

    tag = "br" if chinese else "p"
    if any(node.tag.split("}")[-1] != tag for node in body[1:]):
        raise ValueError("Unexpected chapter markup")
    if chinese:
        # The raw text lives in tails between pairs of breaks, including a repeated title.
        lines = [node.tail.strip() for node in body if node.tail and node.tail.strip()]
        if len(lines) < 3 or lines[0] != title or lines[-1] != "(本章完)":
            raise ValueError("Unexpected raw chapter boundaries")
        return lines[1:-1]
    lines = ["".join(node.itertext()).strip() for node in body[1:]]
    if not all(lines):
        raise ValueError("Empty English paragraph")
    return lines


def interval(pair, size):
    if len(pair) != 2 or any(type(n) is not int for n in pair) or not 1 <= pair[0] <= pair[1] <= size:
        raise ValueError("Invalid inclusive paragraph range")
    return pair


def passage(row, english, chinese):
    chapter = row["chapter"]
    start, end = interval(row["english"], len(english))
    first, last = interval(row["chinese"], len(chinese))
    paragraphs = english[start - 1:end]
    if not 100 <= sum(len(text.split()) for text in paragraphs) <= 220:
        raise ValueError("Passage outside transfer size bounds")

    identifier = digest(["focus-1", chapter, start - 1, end])[:16]
    focus = {
        "id": identifier, "chapter": chapter, "start": start, "english": paragraphs,
        "before": english[max(0, start - 3):start - 1], "after": english[end:end + 2],
    }
    # Correspondence comes from the frozen key. Cues are literal anchors for P5 consumers.
    record = {
        "id": identifier, "first": first, "last": last,
        "first_cue": chinese[first - 1][:12], "last_cue": chinese[last - 1][-12:],
        "confidence": "partial" if row["note"] else "clear", "note": row["note"],
    }
    return align(focus, chinese, record, [])


def build(english, chinese, annotations, expected=ANNOTATIONS):
    rows = load(annotations)
    if digest(rows) != expected:
        raise ValueError("Unrecognized annotation key")
    chapters = [row["chapter"] for row in rows]
    if len(chapters) != 12 or any(type(n) is not int or not 1 <= n <= 40 for n in chapters):
        raise ValueError("Expected twelve early chapters")
    if chapters != sorted(set(chapters)):
        raise ValueError("Expected distinct chapters in order")
    with ZipFile(english) as en, ZipFile(chinese) as zh:
        return [passage(
            row,
            read_chapter(en, row["chapter"], False, row["en_sha256"]),
            read_chapter(zh, row["chapter"], True, row["zh_sha256"]),
        ) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("english", "chinese", "annotations", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        cases = build(args.english, args.chinese, args.annotations)
        save(args.out / "cases.jsonl", cases)
    except (BadZipFile, OSError, RuntimeError, ValueError, ElementTree.ParseError):
        parser.error("Check the private key, registered editions and private output directory")
    print(compact({"cases": len(cases), "partial": sum(c["alignment"]["confidence"] == "partial" for c in cases)}))


if __name__ == "__main__":
    main()
