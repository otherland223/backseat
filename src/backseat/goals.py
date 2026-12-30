"""What the player wants, over hours and restarts. Knows no game, and is no part of the memory.

A quest is a goal that comes from the game. Every change is an event in the diary, so the goals
can be built again from it.

@relation(R-MIND-5, R-MIND-6, scope=file)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

STATES = ("open", "done", "failed", "dropped")
SOURCES = ("person", "game", "human", "self")     # who wants it: somebody in the game, its quest log, the human, the player
MOST_OPEN = 12                                    # more than this is no plan any more


@dataclass(frozen=True)
class GoalChange:
    """A wish of the mind or the human. `id` 0 makes a new goal."""
    id: int = 0
    text: str = ""
    state: str = "open"
    source: str = "self"
    why: str = ""


@dataclass
class Goal:
    text: str
    source: str
    state: str = "open"
    why: str = ""
    quest: str = ""       # its title in the quest log
    first: str = ""       # its first words: a goal that is written again and again drifts away from what was meant


def _same(text: str) -> str:
    return " ".join(text.lower().split()).rstrip(".!")


class Goals:
    def __init__(self):
        self.all: dict[int, Goal] = {}

    def change(self, c: GoalChange, human_spoke: bool = False) -> tuple[str, dict]:
        """What changed, in words and as data for the diary. ("", {}) when nothing did."""
        if c.state not in STATES or c.source not in SOURCES:
            return "", {}
        text = " ".join(c.text.split())[:200]
        number = c.id or next((n for n, g in list(self.all.items()) if g.state == "open" and _same(g.text) == _same(text)), 0)
        old = self.all.get(number)
        if old is None:
            if number or not text or c.state != "open" or sum(not g.quest for g in self.open().values()) >= MOST_OPEN:
                return "", {}
            source = "self" if c.source == "human" and not human_spoke else c.source      # it cannot pretend
            number, new = max(self.all, default=0) + 1, Goal(text, source, "open", c.why, first=text)
        else:
            # Only the human gives up what the human wants, or changes it.
            if old.source == "human" and not human_spoke and (c.state == "dropped" or text not in ("", old.text)):
                return "", {}
            new = Goal(text or old.text, old.source, c.state, c.why or old.why, old.quest, old.first)
            if (_same(new.text), new.state) == (_same(old.text), old.state):
                return "", {}
        self.all[number] = new
        what = "new goal" if old is None else "goal" if new.state == "open" else f"goal {new.state}"
        return f"{what}: {new.text}", {"id": number, **asdict(new)}

    def from_log(self, title: str, state: str, text: str = "") -> tuple[str, dict]:
        """A quest as the log of the game shows it now. The game knows best what is done."""
        if not title or state not in STATES:
            return "", {}
        number, old = next(((n, g) for n, g in list(self.all.items()) if _same(g.quest) == _same(title)), (0, None))
        new = Goal(f"{title}: {text}"[:300] if text else old.text if old else title, "game", state, old.why if old else "", title, old.first if old else title)
        if old and (old.text, old.state) == (new.text, new.state):
            return "", {}
        if old and old.state == "dropped" and state == "open" and old.text == new.text:
            return "", {}                                 # given up, and the log says nothing new
        number = number or max(self.all, default=0) + 1
        self.all[number] = new
        what = {"open": "quest" if old else "new quest", "done": "quest done", "failed": "quest failed"}.get(state, "quest")
        return f"{what}: {new.text}", {"id": number, **asdict(new)}

    def restore(self, data: dict) -> None:
        self.all[data["id"]] = Goal(data["text"], data["source"], data["state"], data["why"], data.get("quest", ""),
                                    data.get("first") or (old.first if (old := self.all.get(data["id"])) else data["text"]))

    def open(self) -> dict[int, Goal]:
        return {n: g for n, g in list(self.all.items()) if g.state == "open"}

    def for_mind(self) -> list[dict]:
        """All open goals, and the last closed ones, so that it does not begin them again."""
        closed = [n for n, g in list(self.all.items()) if g.state != "open"][-5:]
        return [{"id": n, "text": g.text, "state": g.state, "from": g.source}
                | ({"first_words": g.first} if g.first and g.first != g.text and not g.quest else {})
                for n, g in list(self.all.items())
                if g.state == "open" or n in closed]

    def show(self) -> dict:
        """A page for a human to read, in the same form as those of a memory."""
        who = {"person": "somebody in the game", "game": "the quest log", "human": "you", "self": "itself"}
        order = sorted(list(self.all.items()), key=lambda x: (x[1].state == "open", x[0]))      # the page shows the last first
        return {"title": "Its goals", "about": "", "items": [
            {"text": g.text if g.state == "open" else f"{g.text} ({g.state})",
             "note": f"from {who[g.source]}" + (f", because: {g.why}" if g.why else "")} for _, g in order]}
