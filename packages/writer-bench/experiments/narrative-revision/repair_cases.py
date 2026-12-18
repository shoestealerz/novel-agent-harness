"""Paired, original bilingual scenes for the offline repair evaluation."""

import json
from copy import deepcopy
from pathlib import Path


def samples() -> list[dict]:
    """Return independent error and variant readings in scene order."""
    scenes = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    readings = []
    for scene in scenes:
        for variant in ("error", "variant"):
            item = deepcopy(scene)
            target = item["target"] - 1
            english = item["english"]
            if variant == "error":
                english[target] = item["error"]
            control = english.copy()
            if item["control"] is not None:
                control[target] = item["control"]
            readings.append({
                "scene": item["scene"],
                "variant": variant,
                "edition": {
                    "english": english,
                    "chinese": item["chinese"],
                    "control": control,
                    "previous": item["previous"],
                },
                "first": item["first"],
                "second": item["second"],
                "target": item["target"],
            })
    return readings
