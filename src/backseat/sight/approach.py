"""From 'talk to this person' to the key press, with a look before each step.

The mind decides once. This loop walks there, looks again, checks that the game has selected
the right one, corrects, and acts. Only when that fails several times does the mind hear of it.
All parts are generators: each `yield` gives the body a chance to stop.

@relation(R-BODY-8, scope=file)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Generator

from ..ports import Result, Status


@dataclass
class Spot:
    """Where the target is now, and what the game has selected."""
    visible: bool
    x: int = 0
    y: int = 0
    first: tuple | None = None  # a point to pass before, for example a doorway
    label: str = ""             # the name that the game shows
    on_target: bool = False     # this name belongs to the target
    message: str = ""           # for example "It's in use."
    away: bool = False          # the hero was where the target had been, and now it is farther on


def pick(candidates: list[tuple[tuple, int]], expected: tuple | None) -> int | None:
    """Which of several similar ones is meant. `candidates`: (place on the floor, how well it looks
    like the target, 0 to 10). A model sees well but is bad at space, so the place is calculated."""
    def cost(i):
        place, looks = candidates[i]
        if expected is None:
            return -looks / 10
        allowed = max(0.5, 0.4 * math.hypot(*expected))       # farther away, pointing is less exact
        return min(math.dist(place, expected) / allowed, 3) - looks / 10
    good = [i for i in range(len(candidates)) if candidates[i][1] >= 3]
    return min(good, key=cost) if good else None


def sure(candidates: list[tuple[tuple, int]], best: int, expected: tuple | None) -> bool:
    """Is this certainly the one, so that its looks may be remembered? It fits by the looks and by
    the place, and nobody else is near that place."""
    if expected is None or candidates[best][1] < 7:
        return False
    return (math.dist(candidates[best][0], expected) < 0.5
            and all(math.dist(place, expected) > 0.9 for i, (place, _) in enumerate(candidates) if i != best))


def selected(expected: tuple | None, best: tuple | None, looks: int, over_best: bool) -> bool:
    """The game shows a name. Is it the name of the target? The game selects who is straight ahead,
    and the back of the hero hides exactly this one. So a model sees only the others well, and
    the calculated place says more. `best`: the place of the best one that is seen, `over_best`: the
    model says that the name is over it."""
    def ahead(place):
        right, forward = place
        far = math.hypot(right, forward)
        return far < 0.3 or abs(math.atan2(right, forward)) < math.radians(12 if far > 1 else 25)
    if expected is None:
        return over_best
    if best is not None and looks >= 8 and not ahead(best) and math.dist(best, expected) < max(0.5, 0.4 * math.hypot(*expected)):
        return False                     # it is seen clearly, and it is not straight ahead
    return ahead(expected) or (over_best and looks >= 7)


def approach(find: Callable[[], Generator], walk: Callable[[int, int, bool], Generator],
             act: Callable[[Spot], Generator] | None = None, search: Callable[[], Generator] | None = None,
             tries: int = 7, patience: int = 7) -> Generator:
    """`find()` returns a Spot, `walk(x, y, passing)` a Result (passing: a point on the way, not the target), `act(spot)` a Result or None when
    nothing happened, `search()` turns a little when the target is out of view. `patience`: how often
    the hero may stand at the target without the game selecting it. Many things are only decoration."""
    there = silent = 0
    chosen = ""                                            # the name that the game had selected when nothing happened
    why = "it was not reached"
    for n in range(tries):
        spot = yield from find()
        if spot.on_target and act:
            r = yield from act(spot)
            if r is not None:
                return r
            why = f"{spot.label or 'it'} does not react" + (f", the game says: {spot.message}" if spot.message else "")
            chosen = spot.label or "it"
            if (silent := silent + 1) >= 2:                # the game has selected it, and twice nothing happened
                return Result(Status.FAILED, f"{why}, tried twice")
        elif not spot.visible:
            why = "it is out of view"
            if search:
                yield from search()
            continue
        elif spot.away:                                    # it walks: he was not at it, so this does not count
            there = max(0, there - 1)
            why = "each time the hero was there, it had moved on"
        elif spot.label:
            why = f"the game selects {spot.label} and not the target"
        r = yield from walk(*(spot.first or (spot.x, spot.y)), bool(spot.first))
        if r.status is Status.INTERRUPTED:
            return r
        if r.status is not Status.DONE:
            why = r.reason
        elif act and not spot.first and "look again" not in r.reason and (there := there + 1) >= patience:
            if chosen:                                     # it was the right one, and it did not react
                return Result(Status.FAILED, f"stood at it: the game had selected {chosen}, and nothing happened")
            why = why if spot.label else "the game does not select it"
            return Result(Status.FAILED, f"stood at it {there} times: {why}")
        elif act is None and not spot.first and "look again" not in r.reason:
            return r
    return Result(Status.FAILED, f"tried {tries} times: {why}")
