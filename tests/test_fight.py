import pathlib
import sys

import numpy as np
import pytest

pytest.importorskip("Xlib")
sys.path[:0] = [str(pathlib.Path(__file__).parents[1] / "games" / d) for d in ("", "archolos")]
from fight import Guard, fight, foe, is_beast  # noqa: E402

from backseat.ports import Result, Status  # noqa: E402


class Arena:
    """An animal that bites every 1.5 seconds, except when the hero has just jumped back. Time only passes when somebody looks."""

    def __init__(self, name="Young scavenger", there=True, bite=0.25, hit=0.125):
        self.name, self.there, self.bite, self.hit = name, there, bite, hit
        self.stopped, self.fists = 0, False                 # how often a bite stops him from raising his fists
        self.t, self.me, self.it, self.next, self.safe, self.down, self.pressed = 0.0, 1.0, 1.0, 1.5, 0.0, set(), []

    def clock(self):
        return self.t

    def frame(self):
        self.t += 0.02
        if self.there and self.it > 0 and self.t > self.next:
            self.next += 1.5
            if self.t > self.safe:
                self.me = max(0, self.me - self.bite)
        f = np.zeros((720, 1280, 3), np.uint8)
        if self.there and self.it > 0:
            f[14:25, 558:558 + round(164 * self.it)] = (14, 15, 110)
        return f

    def health(self, f):
        return round(self.me, 2)

    def press(self, key):
        self.pressed.append(key)
        if key == "space":
            self.fists, self.stopped = not self.fists and not self.stopped, max(0, self.stopped - 1)
        if key == "w" and "Control_L" in self.down and self.fists:
            self.it = max(0, self.it - self.hit)
        if key == "s":
            self.safe = self.t + 0.6

    def set(self, key, on):
        (self.down.add if on else self.down.discard)(key)

    def release_all(self):
        self.down.clear()

    def turn(self):
        self.pressed.append("turn")
        yield from ()

    def play(self, **how):
        steps = fight(self.frame, self, self.health, lambda f: self.name, self.turn, self.clock, **how)
        while True:
            try:
                next(steps)
            except StopIteration as end:
                assert not self.down and self.pressed[0] == "space"
                return end.value


def test_he_beats_a_weak_animal_and_dies_against_a_strong_one():
    """@relation(R-GAME-3, scope=function)"""
    a = Arena()
    r = a.play()
    assert r.status is Status.DONE and "beaten 1: Young scavenger" in r.reason and "s" in a.pressed and a.pressed[-1] == "space"
    r = Arena("Shadowbeast", bite=1.0, hit=0.01).play()
    assert r.status is Status.FAILED and "dead" in r.reason


def test_he_raises_his_fists_again_when_a_bite_has_stopped_him():
    """@relation(R-BODY-11, scope=function)"""
    a = Arena(bite=0.1)
    a.stopped = 1
    assert a.play().status is Status.DONE


def test_he_never_hits_people():
    """@relation(R-BODY-11, scope=function)"""
    a = Arena("Timo", bite=0)
    r = a.play()
    assert a.it == 1 and "w" not in a.pressed and r.status is Status.FAILED and "only Timo" in r.reason
    assert is_beast("Young scavenger") and is_beast("Bloodfly") and is_beast("Molerat")
    assert not any(map(is_beast, ("Kazeem", "Rupert", "Ana", "Jorn", "Ezekiel", "Bernard", "Robert", "Skeleton arm", "Wolf fur", "")))


def test_nobody_is_there():
    """@relation(R-GAME-3, scope=function)"""
    a = Arena(there=False)
    assert a.play().status is Status.FAILED and a.pressed.count("turn") == 12
    assert foe(a.frame()) == 0
    a = Arena(there=False)
    a.play(comes=5.0, turns=0)                       # he only stands ready
    assert "turn" not in a.pressed and 5 < a.t < 8 and a.pressed == ["space", "space"]


def guard(steps, **now):
    seen = {"health": 1.0, "calm": True, "near": None, "stops": 0} | now
    told, how = [], []

    def defend(ready, begun):
        how.append("ready" if ready else "hurt")
        return steps(seen, begun)
    return Guard(lambda: seen["health"], lambda: seen["calm"], lambda: seen["near"], defend, told.append, lambda: seen["stops"]), seen, told, how


def test_the_guard_defends_only_when_nobody_else_acts():
    """@relation(R-BODY-11, scope=function)"""
    def short(seen, begun):
        yield
        return Result(Status.DONE, "beaten")
    g, seen, told, how = guard(short)
    assert g.once(g.once(None)) == 1.0 and not how
    seen |= {"health": 0.75, "calm": False}          # an action is running, or the human plays
    assert g.once(1.0) is None and not how
    seen["calm"] = True
    with g.hands:
        assert g.once(1.0) == 1.0 and not how        # not forgotten, only later
    assert g.once(1.0) is None and "beaten" in told[0] and how == ["hurt"] and not g.hands.locked()


def test_the_hero_stands_ready_when_an_animal_is_near():
    """@relation(R-BODY-11, scope=function)"""
    def quiet(seen, begun):
        yield
        seen["calm"] = False                         # the player has decided, and nothing attacked
        yield
        raise AssertionError("the action has to wait")
    g, seen, told, how = guard(quiet, near=(1, "wolf"))
    g.once(1.0)
    assert how == ["ready"] and not told and not g.hands.locked()
    seen["calm"] = True
    g.once(1.0)
    assert how == ["ready"]                          # once for each look

    def attack(seen, begun):
        begun()
        seen["calm"] = False
        yield
        yield
        return Result(Status.DONE, "beaten")
    g, seen, told, how = guard(attack, near=(1, "wolf"))
    g.once(1.0)
    assert told                                      # a fight that has begun goes on to its end

    def taken(seen, begun):
        begun()
        while True:
            seen["stops"] += 1                       # the human takes over in the middle
            yield
    g, seen, told, how = guard(taken, near=(1, "wolf"))
    g.once(1.0)
    assert not told and not g.hands.locked()
