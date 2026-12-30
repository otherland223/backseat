"""Notices when the player is getting nowhere.

Each single step can sound reasonable, and still nothing happens for an hour. Nobody sees this who only looks at
the next step. So this counts the decisions since something new happened in the story.

@relation(R-MIND-8, scope=file)
"""
from __future__ import annotations

from collections import Counter

LONG, VERY_LONG = 10, 20        # decisions. In recorded runs that went well, it was nearly always less than ten


class Progress:
    def __init__(self, verbs=("interact", "take_all")):
        """`verbs`: action blocks that change something in the world when they work."""
        self.verbs, self.since, self.last = set(verbs), 0, "the beginning"
        self.tried, self._seen, self._asked = Counter(), set(), False

    def observe(self, e) -> None:
        if e.kind == "decision":
            self.since += 1
            self.tried[e.text.split("}: ")[0].replace("{'target': ", "").strip("{ ")[:90]] += 1
        elif self._is_new(e):
            self.start_again(e.text[:120])

    def _is_new(self, e) -> bool:
        if e.kind == "human":                                   # new words, or the human has played
            return e.text != "stop"
        verb, status = (e.text.split(" ", 2) + ["", ""])[:2]
        if not (e.kind in ("dialogue", "quest") or e.kind == "goal" and e.source == "game"
                or e.kind == "result" and verb in self.verbs and status == "done"):
            return False
        new = e.text not in self._seen                          # the same words again are no progress
        self._seen.add(e.text)
        return new

    def start_again(self, why: str) -> None:
        self.since, self.last, self._asked = 0, why, False
        self.tried.clear()

    @property
    def lost(self) -> bool:
        return self.since >= LONG

    def should_ask(self) -> bool:
        """True once in each stretch without progress, when it has become very long."""
        ask = self.since >= VERY_LONG and not self._asked
        self._asked |= ask
        return ask

    def hint(self) -> str:
        if not self.lost:
            return ""
        tried = "; ".join(f"{what}{f' ({n} times)' if n > 1 else ''}" for what, n in self.tried.most_common(8))
        return (f"You are getting nowhere. For {self.since} decisions nothing new has happened: nobody spoke, no quest changed, "
                f"nothing was used. The last new thing was: {self.last}. Since then you tried: {tried}. One more small step of the "
                "same kind will not help, even when it is cheap. Do something clearly different: go back to where something "
                "happened (go_back, if you have it), or take a way that is not in this list.")
