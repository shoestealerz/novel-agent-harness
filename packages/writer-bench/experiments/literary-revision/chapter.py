"""Prepare one bilingual chapter and publish a separate plain-text review copy."""
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from protocol import private_dir
from reader import versions


# Allow tabs and conventional CR, LF and CRLF endings in ordinary text.
UNSUPPORTED = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u2028\u2029\ufeff]")


def layout(path):
    """Keep the original text and locate only the editable interior of each line."""
    text = Path(path).read_bytes().decode("utf-8")
    offset = 1 if text.startswith("\ufeff") else 0
    if UNSUPPORTED.search(text, offset):
        raise ValueError("Unexpected control character or embedded BOM")
    paragraphs, spans = [], []
    for line in text[offset:].splitlines(keepends=True):
        content = line.strip()
        if content:
            start = offset + len(line) - len(line.lstrip())
            spans.append((start, start + len(content)))
            paragraphs.append(content)
        offset += len(line)
    if not paragraphs:
        raise ValueError("Expected at least one nonblank paragraph")
    return text, paragraphs, spans


def prepare(english_path, chinese_path):
    return {
        "chapter": 1, "split": "custom",
        "english": layout(english_path)[1], "chinese": layout(chinese_path)[1],
    }


def replacements(original, cases, proposals):
    if not cases:
        raise ValueError("No chapter cases")
    for case in cases:
        if (not isinstance(case, dict) or type(case.get("chapter")) is not int or case["chapter"] != 1
                or type(case.get("start")) is not int or not isinstance(case.get("english"), list)
                or not case["english"]):
            raise ValueError("Expected complete custom chapter cases")
    ordered = sorted(cases, key=lambda case: case["start"])
    start = 0
    for case in ordered:
        end = start + len(case["english"])
        if case["start"] != start + 1 or case["english"] != original[start:end]:
            raise ValueError("Cases do not cover the original English in order")
        if (("before" in case and case["before"] != original[max(0, start - 2):start])
                or ("after" in case and case["after"] != original[end:end + 2])):
            raise ValueError("Case context differs from the original English")
        start = end
    if start != len(original):
        raise ValueError("Incomplete chapter coverage")

    # Apply the same ID, digest, method and change-count checks as the review reader.
    try:
        rows, = versions(ordered, [proposals]).values()
    except (KeyError, TypeError):
        raise ValueError("Invalid proposal fields") from None

    result = []
    for case in ordered:
        row = rows[case["id"]]
        if row["status"] not in ("edited", "unchanged"):
            raise ValueError("Expected a complete, valid proposal for every case")
        for line in row["english"]:
            if line != line.strip() or UNSUPPORTED.search(line) or "\n" in line or "\r" in line:
                raise ValueError("Revisions must preserve the original paragraph layout")
            result.append(line)
    return result


def write_copy(english_path, cases, proposals, out):
    """Write one new file in a private directory. Never replace an existing path."""
    text, original, spans = layout(english_path)
    lines = replacements(original, cases, proposals)
    path = Path(out)
    directory = private_dir(path.parent)
    with NamedTemporaryFile(dir=directory) as temp:
        offset = 0
        for (start, end), line in zip(spans, lines, strict=True):
            temp.write(text[offset:start].encode("utf-8"))
            temp.write(line.encode("utf-8"))
            offset = end
        temp.write(text[offset:].encode("utf-8"))
        temp.flush()
        os.link(temp.name, directory / path.name)
