"""Build a standalone reading desk with no network access or persistent browser state."""
from base64 import b64encode
from difflib import SequenceMatcher
from hashlib import sha256
from pathlib import Path
import re

import bootstrap
import evidence
import reader
from accounting import require
from protocol import compact, digest, private_dir

ROOT = Path(__file__).resolve().parent
FIELDS = {"version", "method", "english", "control", "proposal", "chinese", "windows",
          "separators", "flags", "gaps", "checks"}
TOKENS = re.compile(r"\w+(?:[’'-]\w+)*|\s+|[^\s\w]")
KINDS = ("alignment", "meaning", "coverage", "withheld", "continuity")


def _number(n, low, high):
    require(type(n) is int and low <= n <= high)


def _text(s):
    require(isinstance(s, str) and s.strip() and "\0" not in s)


def validate(data):
    require(set(data) == FIELDS and type(data["version"]) is int and data["version"] == 1)
    require(re.fullmatch(r"[a-z]+", data["method"]))
    for name in FIELDS - {"version", "method", "checks"}:
        require(isinstance(data[name], list))
    n, m = len(data["english"]), len(data["chinese"])
    require(n and m and n == len(data["control"]) == len(data["proposal"]))
    for name in ("english", "control", "proposal", "chinese"):
        for line in data[name]:
            _text(line)
    require(len(data["separators"]) == n + 1)
    for i, s in enumerate(data["separators"]):
        require(isinstance(s, str) and not (s.removeprefix("\ufeff") if i == 0 else s).strip())
    checks = data["checks"]
    require(set(checks) == {"audit", "change", "coverage", "supplement"})
    require(all(type(v) is bool for v in checks.values()))
    require(not checks["supplement"] or checks["coverage"])
    bound = 0
    for w in data["windows"]:
        require(set(w) == {"start", "end", "first", "last", "confidence"})
        _number(w["start"], bound + 1, bound + 1)
        _number(w["end"], w["start"], n)
        _number(w["first"], 1, m)
        _number(w["last"], w["first"], m)
        require(w["confidence"] in ("clear", "partial"))
        bound = w["end"]
    require(bound == n)
    for f in data["flags"]:
        require(set(f) == {"start", "end", "kind", "message"} and f["kind"] in KINDS)
        _number(f["start"], 1, n)
        _number(f["end"], f["start"], n)
        _text(f["message"])
    last = anchor = 0
    for g in data["gaps"]:
        require(checks["supplement"] and set(g) == {"first", "last", "after", "english", "reason"})
        _number(g["first"], last + 1, m)
        _number(g["last"], g["first"], m)
        _number(g["after"], anchor, n)
        _text(g["reason"])
        require(isinstance(g["english"], list) and len(g["english"]) == g["last"] - g["first"] + 1)
        for line in g["english"]:
            _text(line)
        last, anchor = g["last"], g["after"]


def diff(left, right):
    """Compact chunks shared by both columns. Keep whitespace exactly as supplied."""
    if left == right:
        return []
    a, b = TOKENS.findall(left), TOKENS.findall(right)
    if len(a) * len(b) > 1_000_000:
        return [[left, right]]
    parts = []
    for tag, i, j, k, l in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        x, y = "".join(a[i:j]), "".join(b[k:l])
        parts.append(x if tag == "equal" else [x, y])
    return parts


def _hash(raw):
    return "sha256-" + b64encode(sha256(raw.encode("utf-8")).digest()).decode("ascii")


def render(data):
    try:
        validate(data)
        comparisons = {name: [diff(a, b) for a, b in zip(data[name], data["proposal"], strict=True)]
                       for name in ("english", "control")}
        payload = compact({"chapter": data, "identity": digest(data), "changes": comparisons})
        for ch in "<>&\u2028\u2029":
            payload = payload.replace(ch, "\\u%04x" % ord(ch))
        script, css, page = [(ROOT / ("desk." + ext)).read_text(encoding="utf-8") for ext in ("js", "css", "html")]
        policy = (f"default-src 'none'; script-src '{_hash(script)}'; style-src '{_hash(css)}'; "
                  "base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'")
        # Insert untrusted manuscript data last. It is JSON, never code or markup.
        for key, value in (("policy", policy), ("style", css), ("script", script), ("data", payload)):
            marker = "@@" + key + "@@"
            require(page.count(marker) == 1)
            page = page.replace(marker, value)
        return page
    except evidence.UNSAFE:
        raise ValueError("Invalid private review data or reading desk assets") from None


def publish(path, data):
    path = Path(path)
    require(path.suffix.lower() == ".html" and not path.is_symlink() and not path.parent.is_symlink())
    private_dir(path.parent)
    page = render(data)
    try:
        reader.publish(path, page)
    except FileExistsError:
        evidence._secure(path)
        require(path.read_bytes() == page.encode("utf-8"))
