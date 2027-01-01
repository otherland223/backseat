"""Fighting animals in Archolos. A program does it, because a model needs seconds for a thought and a bite takes one.

Two hits, then a jump back before the next bite: measured with bare hands against a young scavenger,
4 of 5 won when he waits for it with raised fists. After a bite he hits first: jumping back at once lost 5 of 5.

@relation(R-GAME-3, R-BODY-11, scope=file)
"""
from __future__ import annotations

import re
import threading
import time


from backseat.ports import Event, Result, Status

BEASTS = ("scavenger", "wolf", "warg", "rat", "bloodfly", "goblin", "boar", "snapper", "lizard", "lurker", "shadowbeast",
          "crawler", "harpy", "skeleton", "zombie", "waran", "bug", "spider", "bear", "lynx", "snake", "bird", "beast")
PERIOD, HITS, JUMP = 0.8, 2, 0.5


def foe(f) -> float:
    """How full the bar at the top is, from 0 to 1. It belongs to whoever the hero looks at. 0 when there is none."""
    inside = f[14:25, 558:722].astype(int).mean(0)
    return round(float(((inside[:, 2] > 60) & (inside[:, 2] > 2.5 * inside[:, 1])).mean()), 2)


def is_beast(name: str) -> bool:
    if re.search(r"\b(arms?|bones?|skin|fur|hide|claws?|teeth|tooth|meat|skull|wings?|tongue|heart)\b", name.lower()):
        return False                     # a part of one, which lies on the ground
    return any(w.startswith(b) or w.endswith(b) for w in name.lower().split() for b in BEASTS)


def name_over(f, reader, bottom=470) -> str:
    """The name that the game shows over whoever the hero looks at. Needs about 0.2 s. For things on the ground it is lower."""
    sure = [t for t, s in zip(*reader.find(f[180:bottom, 420:860])) if s > 0.8 and len(t) > 2]
    return sure[0].strip() if sure else ""


def fight(frame, keys, health, name, turn, clock=time.monotonic, longest=45, comes=0.0, turns=12,
          begun=lambda: None):
    """Yields until the fight is over. `name(f)`: who stands before the hero. `turn()`: a part of a turn, as steps.
    `comes`: so many seconds he waits with raised fists for the animal, because then the first hits are his.
    `turns`: how often he turns to look for it. `begun`: called when there is an animal before him.
    He never hits somebody who is not an animal."""
    def wait(seconds):
        end = clock() + seconds
        while clock() < end:
            yield look()

    def look():
        nonlocal me, low, seen, since, hits, bites, who, killed, comes, turns
        f = frame()
        now, bar, t = health(f), foe(f), clock()
        if now is not None:
            if now < me - 0.02:
                bites, since, hits = bites + 1, t, 0
                comes, turns = 0.0, 12                        # it is here, maybe behind him
            me = now
        if bar:
            if who and bar > low + 0.1:                       # another one stands before him
                killed += low <= 0.25
                who = ""
            seen, low = t, bar if not who else min(low, bar)
        return f

    def draw():
        keys.press("space")
        yield from wait(0.5)

    start = seen = since = clock()
    me, low, who, hits, bites, killed, quarters, others = health(frame()) or 0, 1.0, "", 0, 0, 0, 0, ""
    begin, foes, drawn, blows = me, [], False, 0
    try:
        yield from draw()
        drawn = True
        while me and clock() - start < longest:
            f = look()
            bar = foe(f)
            if who and not bar and clock() - seen > 1.0:
                if low <= 0.25:
                    killed += 1
                who, low, quarters, seen = "", 1.0, 0, clock()
            if not who:
                keys.release_all()
                if bar:
                    new = name(f)
                    if is_beast(new):
                        who, low, hits, since = new, bar, 0, clock()
                        foes.append(new)
                        begun()
                        continue
                    others = new or others
                elif killed and clock() - seen > 1.5 or quarters >= turns and clock() - seen > comes:
                    break                                     # nobody is left
                if not killed and (clock() - seen > max(0.7 if not bites else 0.2, comes) or bar):      # after a victory he stays before the body
                    quarters, comes = quarters + 1, 0.0
                    if quarters > turns:
                        break
                    yield from turn()
                yield from wait(0.15)
                continue
            keys.set("Control_L", True)
            if clock() - since >= PERIOD:
                keys.press("s")
                yield from wait(JUMP)
                since, hits = clock(), 0
            elif hits < HITS:
                keys.press("w")
                hits, blows = hits + 1, blows + 1
                yield from wait(0.36)
                if low > 0.98 and blows % 3 == 0:             # a bite has stopped him from raising his fists
                    yield from draw()
                    since, hits = clock(), 0
            else:
                yield from wait(0.03)
    finally:
        keys.release_all()
        if drawn and me:
            keys.press("space")
    yield from wait(0.8 if me else 0)
    them = " and ".join(dict.fromkeys(foes)) or "something that he never got to see"
    cost = f"{bites} bites, health {begin:.0%} -> {me:.0%}"
    if not me:
        return Result(Status.FAILED, f"{them} was stronger, the hero is dead")
    if killed:
        return Result(Status.DONE, f"the hero has beaten {killed}: {them}. {cost}")
    if not foes:
        return Result(Status.FAILED, "no animal was near enough" + (f", only {others}" if others else ""))
    return Result(Status.INTERRUPTED, f"{them} is out of reach now, but not dead. {cost}")


class Guard(threading.Thread):
    """While the player thinks, waits or the game is saved, nobody holds the keys. When an animal is near then, he raises his fists.
    When something hurts him, he strikes back. Without the raised fists he lost 4 of 4 surprise attacks.
    `calm()`: no action is running and the AI has the controls. `near()`: a new sign of an animal that is near, or None.
    `defend(ready, begun)`: a fight as steps. `tell(text)`: afterwards."""

    def __init__(self, health, calm, near, defend, tell, stops):
        super().__init__(daemon=True)
        self.health, self.calm, self.near, self.defend, self.tell, self.stops = health, calm, near, defend, tell, stops
        self.known = None
        self.hands, self.over = threading.Lock(), threading.Event()       # who holds `hands` may press keys

    def run(self) -> None:
        before = None
        while not self.over.wait(0.1):
            before = self.once(before)

    def once(self, before):
        now = self.health()
        if not self.calm() or not now:
            return None
        sign, hurt = self.near(), before is not None and now < before - 0.02
        if not hurt and (sign is None or sign == self.known):
            return now
        self.known = sign
        if not self.hands.acquire(blocking=False):
            return before
        try:
            fights = [1] if hurt else []
            since, steps, result = self.stops(), self.defend(not hurt, lambda: fights.append(1)), None
            try:
                while self.stops() == since and not self.over.is_set() and (fights or self.calm()):
                    next(steps)
                    time.sleep(0.012)
            except StopIteration as end:
                result = end.value
            finally:
                steps.close()
            if result is not None and fights:
                self.tell(f"an animal attacked while the hero waited, and he fought: {result.reason}")
        finally:
            self.hands.release()
        return None


def attacked(text: str) -> Event:
    return Event("result", text, "screen")
