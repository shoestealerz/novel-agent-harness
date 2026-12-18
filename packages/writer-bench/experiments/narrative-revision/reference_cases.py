"""Expand the twelve authored bilingual scenes into independent continuity readings."""
from copy import deepcopy
import json
from pathlib import Path


FILE = Path(__file__).with_name("reference_cases.json")
FIELDS = {"scene", "first", "second", "target", "previous", "chinese", "clean", "variant", "error"}


def _object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Repeated field in a reference scene")
    return result


def _fields(value, names):
    if not isinstance(value, dict) or value.keys() != names:
        raise ValueError("Invalid reference scene fields")


def _paragraphs(lines, limit, minimum=1):
    if (not isinstance(lines, list) or len(lines) < minimum
            or any(not isinstance(s, str) or not s or not s.isprintable() or s != s.strip() for s in lines)
            or sum(map(len, lines)) > limit):
        raise ValueError("Invalid reference scene paragraphs")


def _anchor(point, previous, english, chinese):
    _fields(point, {"previous", "en", "zh"})
    if point["previous"] is not previous:
        raise ValueError("Wrong reference chapter")
    for key, lines in (("en", english), ("zh", chinese)):
        n = point[key]
        if type(n) is not int or not 1 <= n <= len(lines):
            raise ValueError("Invalid one-based reference position")


def _expand(scenes):
    if not isinstance(scenes, list) or len(scenes) != 12:
        raise ValueError("Expected twelve reference scenes")
    results = []
    seen = set()
    preceding = 0
    for number, scene in enumerate(scenes, 1):
        _fields(scene, FIELDS)
        if type(scene["scene"]) is not int or scene["scene"] != number:
            raise ValueError("Expected reference scenes 1 through 12 in order")
        chinese, clean = scene["chinese"], scene["clean"]
        _paragraphs(chinese, 40_000, minimum=8)
        _paragraphs(clean, 80_000, minimum=8)
        for text in (tuple(chinese), tuple(clean)):
            if text in seen:
                raise ValueError("Repeated reference scene")
            seen.add(text)

        first, second, target = scene["first"], scene["second"], scene["target"]
        previous = scene["previous"]
        _anchor(second, False, clean, chinese)
        if previous is None:
            _anchor(first, False, clean, chinese)
            if any(second[key] - first[key] < 4 for key in ("en", "zh")):
                raise ValueError("Expected three intervening paragraphs in each language")
        else:
            preceding += 1
            _fields(previous, {"chinese", "english"})
            _paragraphs(previous["chinese"], 40_000)
            _paragraphs(previous["english"], 80_000)
            _anchor(first, True, previous["english"], previous["chinese"])

        # The two rewrites always occupy the same current English paragraph.
        expected = first["en"] if previous is None else second["en"]
        if type(target) is not int or target != expected:
            raise ValueError("Incorrect current reference target")
        alternatives = dict(clean=clean[target - 1], variant=scene["variant"], error=scene["error"])
        for variant, replacement in alternatives.items():
            english = list(clean)
            english[target - 1] = replacement
            _paragraphs(english, 80_000)
            edition = dict(chinese=list(chinese), english=english, control=list(clean), previous=deepcopy(previous))
            results.append(dict(scene=number, variant=variant, edition=edition, first=dict(first),
                                second=dict(second), target=target if variant == "error" else None))
        if len(set(alternatives.values())) != 3:
            raise ValueError("Expected three distinct readings")
    if preceding != 6:
        raise ValueError("Expected six scenes with preceding fragments")
    return results


def samples():
    """Return fresh scene-major clean, variant and error records. Only edition is reader input."""
    return _expand(json.loads(FILE.read_text(encoding="utf-8"), object_pairs_hook=_object))
