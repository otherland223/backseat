"""A sense of place from the hero's own steps and turns: how far he went, where known places lie, and whether he was here before.

It counts what the body did, as a walker counts his steps. It knows no map, so it is only about right, and it says so.
After a long way he has lost his bearings. Then it says this, and no direction that is only a guess.

@relation(R-SEE-7, scope=file)
"""
from __future__ import annotations

import math

STEPS = 3            # steps of the hero in one unit of the floor
SURE = 120           # steps. Compared with the true places in save games: beyond it a direction was mostly chance.
                     # Up to 40 steps it was wrong by about 10 degrees, from 40 to 120 by 10 to 80, with only 4 measurements each


def direction(right: float, forward: float) -> str:
    a = math.degrees(math.atan2(right, forward))
    side = "right" if a > 0 else "left"
    return "ahead" if abs(a) < 25 else f"ahead to the {side}" if abs(a) < 70 else f"to the {side}" if abs(a) < 115 else \
        f"behind to the {side}" if abs(a) < 160 else "behind"


class Trail:
    """Places are kept as (to the right, forward) of the hero, and move when he turns or walks."""

    KEPT = 12       # ways
    STOPPED = "he was stopped"

    def __init__(self, marks: int = 10, near: float = 4.0, ago: float = 15.0):
        self.places: dict[str, tuple[float, float]] = {}
        self.was_at: dict[str, float] = {}                    # how far he had walked when he stood there
        self.path: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0)]      # where he was, and how far he had walked then
        self.far, self.limit, self.near, self.ago = 0.0, marks, near, ago
        self.ways: list[dict] = []                            # the ways he took: where from, where to, what came of it
        self.saves: dict[str, list] = {}                      # where he stood at a save, a point before him then, and how far he had walked

    def _move(self, f) -> None:
        self.places = {k: f(*p) for k, p in self.places.items()}
        self.path = [(*f(r, fw), far) for r, fw, far in self.path][-300:]
        self.saves = {k: [f(*a), f(*b), far] for k, (a, b, far) in self.saves.items()}
        self.ways = [w | {"start": f(*w["start"]), "end": f(*w["end"])} for w in self.ways]

    def turned(self, camera, steps: float) -> None:
        self._move(lambda r, f: camera.after_turn(r, f, steps))

    def walked(self, now, gone: float) -> None:
        """`now(right, forward)`: where a place is after this walk. `gone`: how far it was."""
        was = now(0.0, 0.0)                                   # where he started, seen from where he is
        self._move(now)                                       # also when he only turned
        if gone < 0.05:
            return
        for i in range(1, max(1, round(gone / 3)) + 1):       # points along the walk, as if it had been straight
            k = i / max(1, round(gone / 3))
            self.path.append((was[0] * (1 - k), was[1] * (1 - k), self.far + gone * k))
        self.far += gone

    def mark(self, name: str) -> None:
        """Remember the place where he stands under this name. The oldest name goes when there are too many."""
        self.places.pop(name, None)
        self.places[name], self.was_at[name] = (0.0, 0.0), self.far
        while len(self.places) > self.limit:
            self.was_at.pop(old := next(iter(self.places)), None)
            self.places.pop(old)

    def sets_out(self, name: str) -> None:
        """He takes a way from here."""
        self.ways = [*self.ways, {"name": name, "start": (0.0, 0.0), "end": (0.0, 0.0), "far": self.far, "steps": 0, "end_was": "", "saw": []}][-self.KEPT:]

    def arrived(self, end_was: str, saw=()) -> None:
        """The way is over here. `end_was`: what came of it, `saw`: what he saw on it."""
        if self.ways:
            w = self.ways[-1]
            self.ways[-1] = w | {"end": (0.0, 0.0), "steps": round((self.far - w["far"]) * STEPS), "end_was": end_was, "saw": list(saw)}

    def died(self, on_a_way: bool = False) -> None:
        """Here he died. `on_a_way`: the way that he was on ended here, too."""
        self.mark("where he died")
        if on_a_way and self.ways:
            self.arrived("he died there", self.ways[-1]["saw"])

    def _where(self, p, was_at: float) -> str:
        """`was_at`: how far he had walked when he stood there."""
        if (since := abs(self.far - was_at) * STEPS) > SURE:
            return f"not known any more, he walked {round(since, -1):.0f} steps since then"
        d = math.hypot(*p)
        return "here" if d < self.near else f"about {round(d * STEPS, -1):.0f} steps {direction(*p)}"

    def _way(self, w: dict) -> str:
        """One way as a walker remembers it. Where it led is a fact, what follows from it is for the player."""
        saw = f" Seen there: {', '.join(w['saw'])}." if w["saw"] else ""
        return f"{w['name']}: from {self._where(w['start'], w['far'])}, {w['steps']} steps to {self._where(w['end'], w['far'] + w['steps'] / STEPS)}. End: {w['end_was']}.{saw}"

    def before(self) -> float | None:
        """How far ago he was at this spot, when he was."""
        old = [self.far - far for r, f, far in self.path if self.ago < self.far - far < SURE / STEPS and math.hypot(r, f) < self.near]
        return min(old) if old else None

    def facts(self) -> list[tuple[str, object]]:
        out: list[tuple[str, object]] = [("trail.steps_walked", round(self.far * STEPS))]
        for name, (r, f) in self.places.items():
            out.append((f"trail.{name}", self._where((r, f), self.was_at.get(name, self.far))))
        if gone := [self._way(w) for w in self.ways if w["end_was"]]:
            out.append(("trail.ways_taken", gone))
        if (ago := self.before()) is not None:
            out.append(("trail.been_here_before", f"yes, about {round(ago * STEPS, -1):.0f} steps of walking ago"))
        return out

    def saved(self, name: str = "last") -> None:
        """The game was saved here."""
        self.saves[name] = [(0.0, 0.0), (0.0, 1.0), self.far]

    def loaded(self, name: str = "last") -> bool:
        """He stands where he stood at this save. What he found since then is still where it was, and he remembers it."""
        if name not in self.saves:
            return False
        (x, y), (ahead_x, ahead_y), far = self.saves[name]
        s, c = ahead_x - x, ahead_y - y
        self._move(lambda r, f: ((r - x) * c - (f - y) * s, (r - x) * s + (f - y) * c))
        self.path, self.far = [p for p in self.path if p[2] <= far] or [(0.0, 0.0, far)], far
        self.ways = [w | {"far": min(w["far"], far)} for w in self.ways]
        return True

    def snapshot(self) -> dict:
        return {"places": self.places, "path": self.path, "far": self.far, "was_at": self.was_at, "saves": self.saves, "ways": self.ways}

    def restore(self, kept: dict) -> None:
        self.places = {k: tuple(p) for k, p in kept["places"].items()}
        self.path, self.far = [tuple(p) for p in kept["path"]], kept["far"]
        self.was_at = dict(kept.get("was_at", {}))
        self.saves = {k: [tuple(a), tuple(b), far] for k, (a, b, far) in kept["saves"].items()}
        self.ways = [w | {"start": tuple(w["start"]), "end": tuple(w["end"])} for w in kept.get("ways", [])]
