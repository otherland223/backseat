"""The memory that the player writes itself. The program stores it and chooses nothing.

A memory has three layers. The store is here: where notes live, how they are ordered, how much space there is,
and the true description of all this for the player. The method is advice on how to use a store, a text of its
own in METHODS. The content is what the player wrote.

Two drawers live for different times: what the player learns about playing goes on into later runs, and
what belongs to this story ends with it. The space is limited, so the player has to choose.

@relation(R-MEM-9, R-MEM-10, R-MEM-11, scope=file)
"""
from __future__ import annotations

import json
from dataclasses import dataclass

DRAWERS = {"how to play": 2000, "this story": 3000}      # the space, in characters
ABOUT = {"how to play": "how this game works. You keep it in every later run.",
         "this story": "this playthrough, also what you want to reach."}
# Advice on how to use a store. The lab compares methods. "own" gives none: the player finds its own way.
METHODS = {
    "own": "What you note, and how, is up to you.",
    "one-thing": "One note holds one thing: a person, a place, a promise, something you decided, or a lesson. "
                 "To change one thing, change only its note, and leave the others as they are.",
    "curious": "Be curious about how this game works, not only about the story. When you do not understand something, note it as an open "
               "question. When you believe something, note it as a guess, with what would show that it is right or wrong. Look for the "
               "chance to try it. When you have seen the answer, change the note: now it is known, or it was wrong. What does not fit "
               "together, for example two notes about the same person, is a question too.",
}


@dataclass(frozen=True)
class NoteChange:
    """`id` 0 makes a new note. An empty text deletes one."""
    id: int = 0
    drawer: str = "this story"
    text: str = ""


class Notebook:
    """Notes with a number, which the player writes, replaces and deletes."""
    name = "notebook"
    longest: int | None = None      # of one note, in characters
    ages = False                    # each note shows how many turns ago it was written
    rewrite = True                  # a note can be replaced

    def __init__(self, space: dict[str, int] = DRAWERS):
        self.space, self.notes, self.last = dict(space), {}, 0
        self.turn, self.written = 0, {}

    RULES = "id 0 makes a new note. The id of a note replaces it, and with an empty text deletes it."

    def describe(self) -> str:
        """How this store works, for the player. Only facts: advice is a method."""
        drawers = "\n".join(f'  "{d}": {ABOUT.get(d, "")}' for d in self.space)
        more = (f" A note holds at most {self.longest} characters." if self.longest else "") + (
            " Each note shows how many turns ago you wrote it." if self.ages else "")
        return ("- notes (optional): your own notebook, `my_notes`. Nobody else writes in it, and nobody corrects it. Apart from it you\n"
                "  remember only what stands in `recent`. All else is gone with the next turn.\n"
                f"  {self.RULES}{more} {len(self.space)} drawers:\n{drawers}\n"
                "  The space is limited, `space` says how much is used.\n")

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
        if old and not self.rewrite:
            return f"note {c.id} cannot be rewritten in this notebook, so nothing was written. Add a new note, and strike the old one", {}
        if self.longest and len(text) > self.longest:
            return f"a note holds at most {self.longest} characters, so this one was NOT written: {text[:80]}... Make it shorter, or two notes", {}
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
        if event.kind == "decision":
            self.turn += 1
        if event.kind == "note" and event.data:
            d = event.data
            self.last = max(self.last, d["id"])
            if d["text"]:
                self.notes[d["id"]], self.written[d["id"]] = (d["drawer"], d["text"]), self.turn
            else:
                self.notes.pop(d["id"], None)

    def grown_from(self, events) -> list[dict]:
        """What a player brings along from an earlier run: how to play, and nothing of the story."""
        old = Notebook(self.space)
        for e in events:
            old.observe(e)
        kept = [t for d, t in old.notes.values() if d == "how to play"]
        return [{"id": self.last + i, "drawer": "how to play", "text": t, "before": ""} for i, t in enumerate(kept, 1)]

    def order(self, item) -> tuple:
        return list(self.space).index(item[1][0]), item[0]

    def recall(self, query: str = "", limit: int = 0) -> list[str]:
        age = (lambda n: f"(written {self.turn - self.written.get(n, self.turn)} turns ago) ") if self.ages else (lambda n: "")
        return [f"#{n} [{d}] {age(n)}{t}" for n, (d, t) in sorted(self.notes.items(), key=self.order)]

    def maintain(self, trigger: str) -> None: pass

    def show(self) -> list[dict]:
        about = {"how to play": "Goes on into later runs.", "this story": "Ends with this playthrough."}
        return [{"title": f"Its notebook: {d}", "about": f"Written only by the player. {about.get(d, '')} {self.room()[d]}.",
                 "items": [{"text": t, "note": f"note {n}"} for n, (e, t) in self.notes.items() if e == d]} for d in self.space]

    def snapshot(self) -> bytes:
        return json.dumps({"notes": self.notes, "last": self.last, "turn": self.turn, "written": self.written}).encode()

    def restore(self, data: bytes) -> None:
        d = json.loads(data)
        self.notes, self.last = {int(n): tuple(x) for n, x in d["notes"].items()}, d["last"]
        self.turn, self.written = d.get("turn", 0), {int(n): at for n, at in d.get("written", {}).items()}


class Cards(Notebook):
    """Many small notes. One is changed, and the others stay as they are."""
    name, longest, ages = "cards", 200, True


class Logbook(Notebook):
    """Entries that are only added, in the order of time. A wrong one is struck out, none is rewritten."""
    name, longest, ages, rewrite = "logbook", 200, True, False
    RULES = ("You add notes, and you never rewrite one. id 0 adds a note. The id of a note with an empty text strikes it out, "
             "and it is gone. The newest note stands last.")

    def order(self, item) -> tuple:
        return (item[0],)
