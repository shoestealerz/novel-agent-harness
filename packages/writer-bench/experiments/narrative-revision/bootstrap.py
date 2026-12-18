"""Locate the existing, versioned literary editing and evaluation modules."""
from pathlib import Path
import sys

LITERARY = Path(__file__).resolve().parent.parent / "literary-revision"
if not (LITERARY / "protocol.py").is_file():
    raise ImportError("Missing sibling literary-revision study")
if str(LITERARY) not in sys.path:
    sys.path.insert(1, str(LITERARY))
