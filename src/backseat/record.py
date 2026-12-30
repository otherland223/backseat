"""What is needed to explain a run later, and to compare it with another one.

@relation(R-STUDY-6, R-QUA-2, scope=file)
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import time

NEEDED = ("program", "model", "settings", "memory", "skills", "save_game", "helped")


def program_version(*folders: pathlib.Path) -> str:
    """A number for exactly this code, also when it was not committed."""
    h = hashlib.sha256()
    for folder in folders:
        for f in sorted(folder.rglob("*")):
            if f.suffix in (".py", ".sh", ".md", ".toml") and f.is_file():
                h.update(str(f.relative_to(folder)).encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()[:12]


def write(folder: pathlib.Path, **entries) -> dict:
    missing = [k for k in NEEDED if k not in entries]
    if missing:
        raise ValueError(f"the record of the run has no {', '.join(missing)}")
    entries = {"started": time.time(), **entries}
    (folder / "run.json").write_text(json.dumps(entries, indent=1, default=str))
    return entries


def add(folder: pathlib.Path, **entries) -> None:
    f, new = folder / "run.json", folder / "run.json.new"
    new.write_text(json.dumps(json.loads(f.read_text()) | entries, indent=1, default=str))
    new.replace(f)                       # the page reads it at the same time


def spent(calls: list[dict]) -> float:
    """US dollars at API prices. With a Claude plan nothing is paid, but it counts towards its limits."""
    return round(sum(c["cost"] for c in calls), 4)


def cost(folder: pathlib.Path) -> tuple[float, bool]:
    """What the whole story cost until now, with all its parts, and if every part is known."""
    try:
        r = json.loads((folder / "run.json").read_text())
    except (OSError, ValueError):
        return 0.0, False
    parts = [r, *r.get("parts", [])]
    return round(sum(p.get("usd") or 0 for p in parts), 4), all("usd" in p for p in parts)


def go_on(folder: pathlib.Path, **entries) -> None:
    """The same story, played further, perhaps with another program. The earlier records are kept."""
    f = folder / "run.json"
    old = json.loads(f.read_text()) if f.exists() else {}
    parts = [*old.pop("parts", []), old]
    write(folder, **entries, parts=parts)


def for_study(folder: pathlib.Path) -> dict:
    """The record of a controlled run. Refuses one that cannot be compared."""
    f = folder / "run.json"
    r = json.loads(f.read_text()) if f.exists() else {}
    missing = [k for k in NEEDED if r.get(k) in (None, "unknown")]      # "helped" is known only at the end
    if missing:
        raise ValueError(f"{folder.name} cannot be used: no {', '.join(missing)}")
    if r.get("parts"):
        raise ValueError(f"{folder.name} cannot be used: it was played in several parts")
    if r["helped"]:
        raise ValueError(f"{folder.name} cannot be used: the human helped")
    return r


def seen(folder: pathlib.Path, situation) -> None:
    """All that the mind got for one decision, so that the same moment can be given to another memory, encoder or model.

    @relation(R-STUDY-1, scope=function)
    """
    from dataclasses import asdict
    data = asdict(situation)
    pictures, file = data.pop("pictures"), folder / "seen.jsonl"
    n = sum(1 for _ in file.open()) if file.exists() else 0
    data["pictures"] = [f"seen-{n:04}-{i}.jpg" for i in range(len(pictures))]
    for name, picture in zip(data["pictures"], pictures):
        (folder / name).write_bytes(picture)
    with file.open("a") as f:
        f.write(json.dumps({"at": time.time(), **data}, default=str) + "\n")
