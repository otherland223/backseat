"""The memory that the player writes itself. The program stores it and chooses nothing.

Two drawers live for different times: what the player learns about playing goes on into later runs, and
what belongs to this story ends with it. The space is limited, so the player has to choose.

@relation(R-MEM-9, R-MEM-10, scope=file)
"""
from __future__ import annotations

import json
from dataclasses import dataclass

DRAWERS = {"how to play": 2000, "this story": 3000}      # the space, in characters


@dataclass(frozen=True)
class NoteChange:
    """`id` 0 makes a new note. An empty text deletes one."""
    id: int = 0
    drawer: str = "this story"
    text: str = ""


class Notebook:
    name = "notebook"

    def __init__(self, space: dict[str, int] = DRAWERS):
        self.space, self.notes, self.last = dict(space), {}, 0

    def used(self, drawer: str) -> int:
        return sum(len(t) for d, t in self.notes.values() if d == drawer)

    def room(self) -> dict[str, str]:
        return {d: f"{self.used(d)} of {most} characters used" for d, most in self.space.items()}

    def check(self, c: NoteChange) -> tuple[str, dict]:
        """The change in words and as data for the diary. Without data it was not possible, and the words say why."""
        text, old = " ".join(c.text.split()), self.notes.get(c.id)
        if c.id and old is None:
            return f"note {c.id} does not exist, nothing was written", {}
        if not text:
            return (f"deleted note {c.id}: {old[1]}", {"id": c.id, "drawer": old[0], "text": ""}) if old else ("", {})
        drawer = c.drawer if c.drawer in self.space else old[0] if old else ""
        if not drawer:
            return f"there is no drawer {c.drawer!r}, nothing was written", {}
        if old == (drawer, text):
            return "", {}
        free = self.space[drawer] - self.used(drawer) + (len(old[1]) if old and old[0] == drawer else 0)
        if len(text) > free:
            return (f"the drawer {drawer!r} has only {free} characters left, so this note was NOT written: {text[:80]}... "
                    "Shorten or delete something first"), {}
        return f"{'changed note ' + str(c.id) if old else 'new note'} [{drawer}]: {text}", {
            "id": c.id or self.last + 1, "drawer": drawer, "text": text, "before": old[1] if old else ""}

    def observe(self, event) -> None:
        """Only its own notes count. So the notebook can be built again from the diary."""
        if event.kind == "note" and event.data:
            d = event.data
            self.last = max(self.last, d["id"])
            if d["text"]:
                self.notes[d["id"]] = (d["drawer"], d["text"])
            else:
                self.notes.pop(d["id"], None)

    def grown_from(self, events) -> list[dict]:
        """What a player brings along from an earlier run: how to play, and nothing of the story."""
        old = Notebook(self.space)
        for e in events:
            old.observe(e)
        kept = [t for d, t in old.notes.values() if d == "how to play"]
        return [{"id": self.last + i, "drawer": "how to play", "text": t, "before": ""} for i, t in enumerate(kept, 1)]

    def recall(self, query: str = "", limit: int = 0) -> list[str]:
        return [f"#{n} [{d}] {t}" for n, (d, t) in sorted(self.notes.items(), key=lambda x: (list(self.space).index(x[1][0]), x[0]))]

    def maintain(self, trigger: str) -> None: pass

    def show(self) -> list[dict]:
        about = {"how to play": "Goes on into later runs.", "this story": "Ends with this playthrough."}
        return [{"title": f"Its notebook: {d}", "about": f"Written only by the player. {about.get(d, '')} {self.room()[d]}.",
                 "items": [{"text": t, "note": f"note {n}"} for n, (e, t) in self.notes.items() if e == d]} for d in self.space]

    def snapshot(self) -> bytes:
        return json.dumps({"notes": self.notes, "last": self.last}).encode()

    def restore(self, data: bytes) -> None:
        d = json.loads(data)
        self.notes, self.last = {int(n): tuple(x) for n, x in d["notes"].items()}, d["last"]
