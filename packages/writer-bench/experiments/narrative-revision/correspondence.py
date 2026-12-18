"""Export candidate sequences only after matching both ends of three succeeding chapters."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import bootstrap
import chapter
import evidence
import locate
from accounting import require
from protocol import compact, digest, private_dir, save
from verify import _rows

FIELDS = {"chapter", "source", "input", "source_sha256", "radius", "status"}


def validate(english, chinese, matches):
    """Return an ordered list of eligible starts. A missing number cannot bridge a gap."""
    eligible = {}
    previous = 0
    last_source = 0
    radius = None
    require(matches)
    for record in matches:
        n, m = record["chapter"], record["source"]
        require(type(n) is int and (not previous or n == previous + 1))
        previous = n
        source, status = record["source_sha256"], record["status"]
        require(record["input"] == english[n].get("sha256"))
        require(type(record["radius"]) is int and record["radius"] > 0)
        if radius is None:
            radius = record["radius"]
        require(radius == record["radius"])
        require((status == "missing") == (english[n]["status"] != "ok"))
        if status != "exact":
            require(set(record) == FIELDS and m is None and source is None)
            require(status in ("absent", "partial", "missing", "unsupported"))
            continue
        require(set(record) == FIELDS.union(locate.CUES))
        require(type(m) is int and m > last_source and abs(m - n) <= radius)
        require(chinese[m]["status"] == "ok" and source == chinese[m]["sha256"])
        require(locate.supported(english[n]["paragraphs"], record["en_start"], record["en_end"], 450))
        hits = [k for k, row in chinese.items() if row["status"] == "ok" and abs(k - n) <= radius
                and locate.supported(row["paragraphs"], record["zh_start"], record["zh_end"], 240)]
        require(hits == [m])
        eligible[n] = m
        last_source = m
    return [n for n, m in eligible.items() if eligible.get(n + 1) == m + 1 and eligible.get(n + 2) == m + 2]


def _write(path, paragraphs):
    require(all(p.strip() == p and p.splitlines() == [p] and not chapter.UNSUPPORTED.search(p)
                for p in paragraphs))
    payload = ("\n\n".join(paragraphs) + "\n").encode("utf-8")
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(payload)
    try:
        try:
            os.link(tmp, path)
        except FileExistsError:
            evidence._secure(path)
            require(path.read_bytes() == payload)
    finally:
        tmp.unlink()


def run(args):
    english, chinese = locate.edition(args.english), locate.edition(args.chinese)
    rows = []
    for path in args.matches:
        require(path.name == "matches.jsonl" and not path.parent.is_symlink())
        evidence._secure(path)
        config = evidence._record(path.parent / "search.json")
        require(config["english"] == digest(english) and config["chinese"] == digest(chinese))
        batch = _rows(path)
        require((batch[0]["chapter"], batch[-1]["chapter"]) == (config["start"], config["end"]))
        require(all(r["radius"] == config["radius"] for r in batch))
        rows.extend(batch)
    starts = validate(english, chinese, rows)
    require(not args.out.is_symlink())
    root = private_dir(args.out)
    keep = {n + i for n in starts for i in range(3)}
    save(root / "selection.json", [dict(english=digest(english), chinese=digest(chinese),
                                         matches=digest(rows), starts=starts)])
    for record in rows:
        n = record["chapter"]
        if n in keep:
            _write(root / f"{n}-english.txt", english[n]["paragraphs"])
            _write(root / f"{n}-chinese.txt", chinese[record["source"]]["paragraphs"])
    return dict(examined=len(rows), exact=sum(row["status"] == "exact" for row in rows),
                triples=len(starts), exported=len(keep))


if __name__ == "__main__":
    cli = evidence.Parser(prog="correspondence.py", description=__doc__)
    for option in ("english", "chinese", "out"):
        cli.add_argument("--" + option, required=True, type=Path)
    cli.add_argument("--matches", required=True, type=Path, action="append")
    try:
        print(compact(run(cli.parse_args())))
    except evidence.UNSAFE:
        cli.error("")
