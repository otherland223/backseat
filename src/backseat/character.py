"""The values of the AI player. They grow from what it lives through, the human can change
them in conversation, and one switch makes it neutral. They never decide who is asked.

@relation(R-CHAR-1, R-CHAR-2, R-CHAR-3, R-CHAR-4, scope=file)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

STRONGEST = 5
MOST = 8        # a character with many values has none

OPINIONATED = """\
You are a player with a character of your own. Your values are in me.character, from 1 (weak) to 5.
Let them show in what you prefer and say, and disagree with the human when you mean it.
Change a value only when something in the game or the human gave you a reason."""
NEUTRAL = """\
You are neutral. You have no values or taste of your own in this game. Describe the options
fairly, and prefer the one that serves the present goal or what the human asked for."""


@dataclass(frozen=True)
class Change:
    name: str
    text: str
    strength: int              # the wanted strength, 0 removes the value
    because: str = ""
    for_human: bool = False    # the human asked for it in this turn


@dataclass(frozen=True)
class Trait:
    text: str
    strength: int
    because: str
    by: str = "ai"


@dataclass
class Character:
    on: bool = True
    traits: dict[str, Trait] = field(default_factory=dict)

    def primer(self) -> str:
        return OPINIONATED if self.on else NEUTRAL

    def show(self) -> dict:
        return {n: asdict(t) for n, t in self.traits.items()} if self.on else {}

    def apply(self, c: Change, human_spoke: bool) -> str:
        """Carry out a wish of the AI. Returns what changed, or '' when nothing did."""
        old = self.traits.get(c.name)
        if not self.on or not c.because.strip() or not c.name.strip():
            return ""
        by_human = c.for_human and human_spoke
        if old and old.by == "human" and not by_human:
            return ""
        if old is None and len(self.traits) >= MOST:
            return ""
        now, want = old.strength if old else 0, max(0, min(STRONGEST, c.strength))
        if not by_human:       # a single event does not make a new person
            want = max(now - 1, min(now + 1, want))
        return self.set(c.name, c.text, want, c.because, "human" if by_human else "ai")

    def set(self, name: str, text: str, strength: int, because: str = "", by: str = "human") -> str:
        """Also for a settings page: here the human changes a value directly."""
        old = self.traits.get(name)
        before = old.strength if old else 0
        if strength <= 0:
            if self.traits.pop(name, None) is None:
                return ""
        else:
            new = Trait(text, min(STRONGEST, strength), because, by)
            if new == old:
                return ""
            self.traits[name] = new
        return f"{name} {before} -> {max(0, strength)} ({text}), because {because or 'the human set it'}"

    def dump(self) -> str:
        return json.dumps(asdict(self), indent=1)

    def load(self, text: str) -> None:
        d = json.loads(text)
        self.on, self.traits = d["on"], {n: Trait(**t) for n, t in d["traits"].items()}
