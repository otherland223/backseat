"""A sense of place from the hero's own steps and turns: how far he went, where known places lie, and whether he was here before.

It counts what the body did, as a walker counts his steps. It knows no map, so it is only about right, and it says so.

@relation(R-SEE-7, scope=file)
"""
from __future__ import annotations

import math

STEPS = 3            # steps of the hero in one unit of the floor


def direction(right: float, forward: float) -> str:
    a = math.degrees(math.atan2(right, forward))
    side = "right" if a > 0 else "left"
    return "ahead" if abs(a) < 25 else f"ahead to the {side}" if abs(a) < 70 else f"to the {side}" if abs(a) < 115 else \
        f"behind to the {side}" if abs(a) < 160 else "behind"


class Trail:
    """Places are kept as (to the right, forward) of the hero, and move when he turns or walks."""

    def __init__(self, marks: int = 10, near: float = 4.0, ago: float = 15.0):
        self.places: dict[str, tuple[float, float]] = {}
        self.path: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0)]      # where he was, and how far he had walked then
        self.far, self.limit, self.near, self.ago = 0.0, marks, near, ago
        self.saves: dict[str, list] = {}                      # where he stood at a save, a point before him then, and how far he had walked

    def _move(self, f) -> None:
        self.places = {k: f(*p) for k, p in self.places.items()}
        self.path = [(*f(r, fw), far) for r, fw, far in self.path][-300:]
        self.saves = {k: [f(*a), f(*b), far] for k, (a, b, far) in self.saves.items()}

    def turned(self, camera, steps: float) -> None:
        self._move(lambda r, f: camera.after_turn(r, f, steps))

    def walked(self, now, gone: float) -> None:
        """`now(right, forward)`: where a place is after this walk. `gone`: how far it was."""
        if gone < 0.05:
            return
        was = now(0.0, 0.0)                                   # where he started, seen from where he is
        self._move(now)
        for i in range(1, max(1, round(gone / 3)) + 1):       # points along the walk, as if it had been straight
            k = i / max(1, round(gone / 3))
            self.path.append((was[0] * (1 - k), was[1] * (1 - k), self.far + gone * k))
        self.far += gone

    def mark(self, name: str) -> None:
        """Remember the place where he stands under this name. The oldest name goes when there are too many."""
        self.places.pop(name, None)
        self.places[name] = (0.0, 0.0)
        while len(self.places) > self.limit:
            self.places.pop(next(iter(self.places)))

    def before(self) -> float | None:
        """How far ago he was at this spot, when he was."""
        old = [self.far - far for r, f, far in self.path if self.far - far > self.ago and math.hypot(r, f) < self.near]
        return min(old) if old else None

    def facts(self) -> list[tuple[str, object]]:
        out: list[tuple[str, object]] = [("trail.steps_walked", round(self.far * STEPS))]
        for name, (r, f) in self.places.items():
            d = math.hypot(r, f)
            out.append((f"trail.{name}", "here" if d < self.near else f"about {round(d * STEPS, -1):.0f} steps {direction(r, f)}"))
        if (ago := self.before()) is not None:
            out.append(("trail.been_here_before", f"yes, about {round(ago * STEPS, -1):.0f} steps of walking ago. He walks in a circle or back"))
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
        return True

    def snapshot(self) -> dict:
        return {"places": self.places, "path": self.path, "far": self.far, "saves": self.saves}

    def restore(self, kept: dict) -> None:
        self.places = {k: tuple(p) for k, p in kept["places"].items()}
        self.path, self.far = [tuple(p) for p in kept["path"]], kept["far"]
        self.saves = {k: [tuple(a), tuple(b), far] for k, (a, b, far) in kept["saves"].items()}
