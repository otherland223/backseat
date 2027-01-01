"""The bag of the hero in Archolos: read what is in it, and eat, wield or light something. No model is needed.

@relation(R-GAME-3, scope=file)
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

import numpy as np

from backseat.ports import Result, Status

LEFT, RIGHT = 35, 895                # where the table of a chest begins, and the one of the bag
ABOUT = (slice(525, 715), slice(270, 1010))


def things_in(f, x0: int) -> list[bool] | None:
    """For each place of the table, whether something is in it. None when there is no table."""
    # Light lines every 70 pixels.
    g = f[250:510].astype(int).mean(2)
    lines = [g[:, x0 + x - 2:x0 + x + 3].max(1) for x in range(0, 351, 70)]
    cells = [g[:, x0 + x - 22:x0 + x - 14].mean(1) for x in range(35, 351, 70)]
    if np.mean(lines) - np.mean(cells) < 12 or min(np.median(x) for x in lines) - np.median(cells) < 12:
        return None
    cells = [f[y + 12:y + 58, x0 + x + 12:x0 + x + 58].astype(int).mean(2) for y in range(103, 520, 70) for x in range(0, 345, 70)]
    return [float(c.std()) > 3.7 for c in cells]         # measured: empty 3.0, the darkest thing 4.4


def in_use(f, i: int) -> bool:
    """The game shows the place of what the hero wields or wears in red."""
    y, x = 103 + 70 * (i // 5), RIGHT + 70 * (i % 5)
    blue, green, red = np.median(f[y + 5:y + 12, x + 8:x + 62].reshape(-1, 3), 0)      # the rim, without the thing
    return bool(red > 1.8 * max(blue, green))


def described(texts) -> tuple[str, str]:
    """The name of a thing, and what it can do. The reader gives a number apart from the words before it."""
    texts = [t.strip() for t in texts or () if t.strip()]
    if not texts:
        return "", ""
    about = re.sub(r": \| (?=\d)", ": ", " | ".join(texts[1:]))
    keep = [p for p in about.split(" | ") if not re.match(r"(Value|Ingredient)", p) and not p.isdigit()]
    return texts[0], ", ".join(keep)


USED = ", in use now"


class Bag:
    """`text(picture)`: the lines of text in it."""

    def __init__(self, frame, keys, pause, health, text):
        self.frame, self.keys, self.pause, self.health, self.text = frame, keys, pause, health, text
        self.things: dict[str, str] = {}
        self.taken: list[str] = []                   # since the last look
        self.seen = self.old = False                 # was it ever looked into, and was the game loaded since then

    def facts(self) -> list[tuple[str, str]]:
        """What the player saw the last time he looked, so that he does not have to keep it in mind. Nothing before he looked."""
        new = [("hero.took_since_then", "took or used, not looked into the bag since: " + ", ".join(self.taken))] if self.taken else []
        if not self.seen:
            return new
        when = "as last seen, before the game was loaded, so it can be different now: " if self.old else "as last seen: "
        armed = [k for k, about in self.things.items() if "weapon" in about and about.endswith(USED)]
        return [("hero.weapon_in_hand", when + (armed[0] if armed else "none")),
                ("hero.bag", when + ("; ".join(f"{k} ({a})" if a else k for k, a in self.things.items()) or "empty")), *new]

    def _open(self):
        for _ in range(4):                           # while he still drinks, the key does nothing
            self.keys.press("Tab")
            for _ in range(10):
                yield from self.pause(0.1)
                if (now := things_in(self.frame(), RIGHT)) is not None:
                    yield from self.pause(0.3)
                    for _ in range(sum(now)):        # the place from the last time is still chosen
                        self.keys.press("Left")
                        yield from self.pause(0.05)
                    return sum(now)
        return None

    def _close(self):
        for _ in range(8):                           # while he still drinks, the key does nothing
            if things_in(self.frame(), RIGHT) is None:
                return
            self.keys.press("Tab")
            yield from self.pause(0.7)

    def look(self):
        for _ in range(2):
            r = yield from self._look()
            if r.status is Status.DONE:
                break
        return r

    def _look(self):
        n = yield from self._open()
        if n is None:
            return Result(Status.FAILED, "the bag did not open")
        pages = []
        for i in range(n):
            yield from self.pause(0.2)
            f = self.frame()
            pages.append((f[ABOUT], in_use(f, i)))
            self.keys.press("Right")
        yield from self._close()
        found = {}
        for p, used in pages:                              # after it is closed, because the game goes on meanwhile
            name, about = described(self.text(p))
            if name.isascii() and name:
                found[name] = about + USED * used
            yield
        if len(found) * 2 < n:                       # seen once: one word of nonsense instead of six things
            return Result(Status.FAILED, "the bag could not be read")
        self.things, self.seen, self.old, self.taken = found, True, False, []
        return Result(Status.DONE, "in the bag: " + ("; ".join(f"{n} ({a})" if a else n for n, a in self.things.items()) or "nothing"))

    def _is(self, read: str, item: str) -> bool:
        """Is this the thing? A letter may be read wrongly, but another thing that he knows is never taken for it."""
        return read == item or (read not in self.things and SequenceMatcher(None, read.lower(), item.lower()).ratio() >= 0.7)

    def use(self, item):
        before, n = self.health(self.frame()), (yield from self._open())
        if n is None:
            return Result(Status.FAILED, "the bag did not open")
        for look in range(2 * n):                          # twice, because one reading can be wrong
            i = look % n
            if look == n:
                for _ in range(n):
                    self.keys.press("Left")
                    yield from self.pause(0.05)
            yield from self.pause(0.2 if look < n else 0.4)
            if self._is(described(self.text(self.frame()[ABOUT]))[0], item):
                break
            self.keys.press("Right")
        else:
            yield from self._close()
            self.things.pop(item, None)
            return Result(Status.FAILED, f"{item} is not in the bag")
        shown = self.frame()
        self.keys.press("Control_L")
        yield from self.pause(1.0)
        f = self.frame()
        left = things_in(f, RIGHT)
        gone, was, wields = left is not None and sum(left) < n, in_use(shown, i), left is not None and in_use(f, i)
        yield from self._close()
        yield from self.pause(0.8)
        now = self.health(self.frame())
        if gone:
            self.things.pop(item, None)
        elif was or wields:                          # a weapon or clothes: what he wields instead is known, too
            kind = self.things.get(item, "").split(USED)[0]
            hand = lambda about: "weapon" in about
            self.things = {k: a.split(USED)[0] if k == item or wields and hand(a) and hand(kind) else a for k, a in self.things.items()}
            if wields:
                self.things[item] = kind + USED
        text = f"used {item}"
        if before is not None and now is not None and abs(now - before) > 0.01:
            text += f", health {before:.0%} -> {now:.0%}"
        elif not gone:
            text += ". He has it in use from now on" if wields else ". He has put it away" if was else ", but nothing changed. Perhaps he is not strong enough"
        return Result(Status.DONE, text)
