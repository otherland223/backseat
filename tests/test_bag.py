import pathlib
import sys

import numpy as np
import pytest

pytest.importorskip("Xlib")
sys.path[:0] = [str(pathlib.Path(__file__).parents[1] / "games" / d) for d in ("", "archolos")]
from bag import RIGHT, Bag, described, things_in  # noqa: E402

from backseat.ports import Status  # noqa: E402


class Game:
    """A bag with the things in a row. The chosen one is remembered when it is closed, as in the game."""

    def __init__(self, *things):
        self.things, self.at, self.open, self.health, self.busy, self.worn = list(things), len(things) - 1, False, 0.25, 0, None

    def frame(self):
        f = np.full((720, 1280, 3), 20, np.uint8)
        if self.open:
            for x in range(0, 351, 70):
                f[103:523, RIGHT + x - 1:RIGHT + x + 2] = 90
            for i in range(len(self.things)):
                y, x = 103 + 70 * (i // 5), RIGHT + 70 * (i % 5)
                if i == self.worn:
                    f[y + 3:y + 67, x + 3:x + 67] = (10, 10, 90)
                f[y + 25:y + 45, x + 25:x + 45] = 160
        return f

    def press(self, key):
        if key == "Tab":
            self.open, self.busy = not self.open and not self.busy, max(0, self.busy - 1)
        elif key == "Control_L" and self.things[self.at][0] == "Forest berry":
            self.health += 0.17
            self.things.pop(self.at)
            self.busy = 2                           # he eats, after the bag is closed
        elif key == "Control_L" and "arm" in self.things[self.at][0]:
            self.worn = None if self.worn == self.at else self.at
        self.at = max(0, min(len(self.things) - 1, self.at + {"Left": -1, "Right": 1}.get(key, 0)))

    def bag(self):
        def pause(seconds):
            yield
        return Bag(self.frame, self, pause, lambda f: self.health, lambda f: self.things[self.at] if self.open else self.pages.pop(0))


def run(steps):
    while True:
        try:
            next(steps)
        except StopIteration as end:
            return end.value


ARM = ("Skeleton arm", "Torn from the dead.", "Edge damage:", "5", "One-handed weapon.", "Value:", "2")
BERRY = ("Forest berry", "Ingredient in cooked dishes.", "Health points restore:", "7", "Value:", "5")


def test_a_thing_is_described_without_its_price():
    """@relation(R-GAME-3, scope=function)"""
    assert described(ARM) == ("Skeleton arm", "Torn from the dead., Edge damage: 5, One-handed weapon.")
    assert described(BERRY) == ("Forest berry", "Health points restore: 7") and described(None) == ("", "")


def test_he_reads_the_bag_and_uses_what_is_in_it():
    """@relation(R-GAME-3, scope=function)"""
    g = Game(ARM, BERRY, ("Torch", "Unburned torch."))
    assert things_in(g.frame(), RIGHT) is None
    g.pages, bag = list(g.things), g.bag()
    r = run(bag.look())
    assert list(bag.things) == ["Skeleton arm", "Forest berry", "Torch"] and "Edge damage: 5" in r.reason and not g.open
    r = run(bag.use("Forest berry"))
    assert r.reason == "used Forest berry, health 25% -> 42%" and "Forest berry" not in bag.things and not g.open
    assert "in use from now on" in run(bag.use("Skeleton arm")).reason and "Skeleton arm" in bag.things
    g.pages = list(g.things)
    assert "Range" not in run(bag.look()).reason and "in use now" in bag.things["Skeleton arm"] and "in use" not in bag.things["Torch"]
    assert "put it away" in run(bag.use("Skeleton arm")).reason and "nothing changed" in run(bag.use("Torch")).reason
    assert run(bag.use("Sword")).status is Status.FAILED and not g.open


def test_nonsense_is_not_what_he_carries():
    """@relation(R-GAME-3, scope=function)"""
    g = Game(ARM, BERRY, ("Torch", "Unburned torch."))
    g.pages, bag = [("\u4e09\u4eba",), (), ()] + list(g.things), g.bag()
    assert "Forest berry" in run(bag.look()).reason                  # the second look is right
    g.pages = [("\u4e09\u4eba",), (), ()] * 2
    assert run(bag.look()).status is Status.FAILED and "Forest berry" in bag.things


def test_a_misread_name_does_not_hide_a_thing():
    """@relation(R-GAME-3, scope=function)"""
    game = Game(ARM, BERRY)
    bag, texts = game.bag(), []
    right = bag.text
    bag.things = {"Skeleton arm": "", "Forest berry": ""}

    def once_wrong(f):                              # the first look at the berry reads nonsense
        t = right(f)
        texts.append(t)
        return ("~~",) if t[0] == "Forest berry" and sum(x[0] == "Forest berry" for x in texts) == 1 else t
    bag.text = once_wrong
    assert "health 25% -> 42%" in run(bag.use("Forest berry")).reason
    assert bag._is("Fores1 berry", "Forest berry")                             # one letter is wrong
    assert not bag._is("Skeleton arm", "Skeleton arms")                        # a known thing is only itself
    assert "not in the bag" in run(bag.use("Crossbow")).reason


def test_what_was_in_the_bag_stays_in_view():
    """@relation(R-GAME-3, scope=function)"""
    b = Bag(None, None, None, None, None)
    assert b.facts() == []                                         # he has not looked yet, and is told nothing
    b.things, b.seen = {"Skeleton arm": "Edge damage: 5, One-handed weapon.", "Milk": ""}, True
    assert dict(b.facts()) == {"hero.weapon_in_hand": "as last seen: none",
                               "hero.bag": "as last seen: Skeleton arm (Edge damage: 5, One-handed weapon.); Milk"}
    b.taken.append("Healing plant")
    assert dict(b.facts())["hero.took_since_then"].endswith("since: Healing plant")
    b.things["Skeleton arm"] += ", in use now"
    b.old = True
    assert dict(b.facts())["hero.weapon_in_hand"].endswith("so it can be different now: Skeleton arm")
