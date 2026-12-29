"""The text of a release, from CHANGES.md. Usage: python3 tests/notes.py v1.2.3"""
import re
import sys
from pathlib import Path

version = sys.argv[1].lstrip("v")
text = (Path(__file__).resolve().parents[1] / "CHANGES.md").read_text()
found = re.search(rf"(?ms)^## {re.escape(version)}, .*?\n(.*?)(?=^## |\Z)", text)
if not found:
    sys.exit(f"CHANGES.md has nothing about {version}")
print(found[1].strip())
