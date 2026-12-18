"""Render a private, opt-in companion to the continuity review desk."""
from pathlib import Path
import stat

import bootstrap
import chapter
import desk
import evidence
import reader
from accounting import require
from protocol import compact, digest, private_dir

ROOT = Path(__file__).resolve().parent
FIELDS = {"number", "origin", "text", "reason", "connection"}


def _line(text):
    desk._text(text)
    require(text == text.strip() and "\r" not in text and "\n" not in text)
    require(not chapter.UNSUPPORTED.search(text))


def _validate(data, fixes):
    desk.validate(data)
    # Every line that can reach the plain-text download must occupy one
    # paragraph. Only the original separators may supply line breaks.
    for key in ("english", "control", "proposal"):
        for line in data[key]:
            _line(line)
    for gap in data["gaps"]:
        for line in gap["english"]:
            _line(line)
    for i, value in enumerate(data["separators"]):
        require(not chapter.UNSUPPORTED.search(value.removeprefix("\ufeff") if i == 0 else value))
        if 0 < i < len(data["english"]):
            require("\n" in value or "\r" in value)

    require(isinstance(fixes, list) and len(fixes) <= 8)
    last = 0
    for fix in fixes:
        require(isinstance(fix, dict) and set(fix) == FIELDS)
        number = fix["number"]
        desk._number(number, last + 1, len(data["proposal"]))
        last = number
        require(fix["origin"] in ("control", "patch"))
        for key in ("reason", "connection"):
            desk._text(fix[key])
        _line(fix["text"])
        require(fix["text"] != data["proposal"][number - 1])
        if fix["origin"] == "control":
            require(fix["text"] == data["control"][number - 1])


def _asset(name):
    path = ROOT / name
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return path.read_text(encoding="utf-8")


def render(data, fixes):
    """Keep the frozen desk identity independent of optional substitutions."""
    try:
        _validate(data, fixes)
        changes = [desk.diff(data["proposal"][f["number"] - 1], f["text"]) for f in fixes]
        payload = compact(dict(chapter=data, identity=digest(data), fixes=fixes, changes=changes))
        for char in "<>&\u2028\u2029":
            payload = payload.replace(char, "\\u%04x" % ord(char))
        payload.encode("utf-8")

        html, css, script = map(_asset, ("repairs.html", "repairs.css", "repairs.js"))
        policy = (f"default-src 'none'; script-src '{desk._hash(script)}'; style-src '{desk._hash(css)}'; "
                  "base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'")
        # The last replacement is inert JSON and may itself contain template markers.
        for key, value in (("policy", policy), ("style", css), ("script", script), ("data", payload)):
            marker = "@@" + key + "@@"
            require(html.count(marker) == 1)
            html = html.replace(marker, value)
        return html
    except evidence.UNSAFE:
        raise ValueError("Check the review data, repair records and companion page assets") from None


def publish(path, data, fixes):
    """Publish an owner-only file once. Accept an exact repeat without writing."""
    try:
        path = Path(path).expanduser()
        require(path.suffix.lower() == ".html" and not path.is_symlink() and not path.parent.is_symlink())
        page = render(data, fixes)
        root = private_dir(path.parent)
        evidence._secure(root, directory=True)
        target = root / path.name
        if not target.exists():
            try:
                reader.publish(target, page)
                return
            except FileExistsError:
                pass  # Another writer may have published the identical page.
        evidence._secure(target)
        require(target.read_bytes() == page.encode("utf-8"))
    except evidence.UNSAFE:
        raise ValueError("Check the private HTML destination and repair records") from None
