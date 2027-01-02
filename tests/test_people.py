"""The quick eye for people, without the trained model: somebody else says where the people are."""
import math

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

import test_archolos  # noqa: E402,F401  the way to the files of the game
from test_sight import CAMERA, Floor  # noqa: E402

from backseat.ports import Status  # noqa: E402
from backseat.sight.people import LOST, After, Crowd, Person, near  # noqa: E402
from backseat.sight.walk import Walk  # noqa: E402


def test_says_where_somebody_is_now_who_stood_at_a_point():
    """@relation(R-BODY-7, scope=function)"""
    time, people = [0.0], [Person(300, 400, 100), Person(360, 400, 100)]
    c = Crowd(lambda: None, lambda f: list(people), lambda: time[0])
    c.begin(None)
    for _ in range(10):                                  # one walks to the right behind the other, who stands
        time[0] += 0.15
        people[0] = Person(people[0].x - 15, 400, 100)
        c.look()
    assert c.now(305, 410).x == 150 and c.now(360, 400).x == 360
    assert c.now(900, 400) is None                       # nobody was there
    people.pop(0)
    time[0] += LOST + 0.1
    c.look()
    assert c.now(305, 410) is None                       # he is gone, and nobody else is taken for him
    c.end()
    assert c.now(360, 400) is None                       # the hero has moved


def test_a_point_beside_the_feet_still_means_the_nearest_one():
    """@relation(R-BODY-7, scope=function)"""
    far, close = Person(500, 300, 40), Person(540, 300, 40)
    assert near([far, close], 535, 310) is close and near([far, close], 600, 300) is None


class Job:
    def __init__(self, result): self.result = lambda: result
    def done(self): return True


@pytest.mark.parametrize("seen", [True, False])
def test_goes_after_somebody_who_walks_on(seen):
    """@relation(R-BODY-7, scope=function)"""
    floor, other = Floor(), np.array([0.3, 2.5])
    speed = np.array([0.25, 0.35])                       # slower than the hero

    def where():
        c, s = math.cos(floor.angle), math.sin(floor.angle)
        x, y = other + speed * floor.time - floor.at
        return x * c - y * s, x * s + y * c

    def find(picture):
        x, y = map(float, CAMERA.picture(*where()))
        return [Person(x, y, 60), Person(40, 200, 60)] if seen else []     # somebody else stands far to the left
    x, y = map(float, CAMERA.picture(*where()))
    w = Walk(floor.see, floor.forward, floor.turn, CAMERA, x, y, reach=0.9, clock=floor.clock)
    a = After(w, Crowd(floor.see, find, floor.clock), floor.see, (x, y), 0.9, floor.clock, lambda f, p: Job(f(p)))
    while (r := a.poll()) is None:
        pass
    right, forward = where()
    assert r.status is Status.DONE and not floor.running
    if seen:
        assert r.reason.startswith(After.THERE) and math.hypot(right, forward) < 1.3 and abs(math.atan2(right, forward)) < 0.4
    else:
        assert not r.reason.startswith(After.THERE) and math.hypot(right, forward) > 1.5      # the old way: he comes too late


def test_only_a_name_and_who_lies_on_the_ground():
    """@relation(R-BODY-8, scope=function)"""
    adapter = pytest.importorskip("adapter")
    assert adapter.only_name("Fabio") and not adapter.only_name("Fabio, man in a cloak") and not adapter.only_name("man, grey cloak")
    assert adapter.lies("dead man, lying on sand") and adapter.lies("Urs' corpse") and not adapter.lies("somebody, standing")
    told = adapter.seen_instead(["a woman", "two in the cave entrance", "a woman"])
    assert told == ". In view meanwhile: two in the cave entrance | a woman" and adapter.seen_instead([]) == ""


def test_who_was_named_on_the_way_is_a_person_and_no_thing():
    """@relation(R-BODY-8, scope=function)"""
    from types import SimpleNamespace
    adapter = pytest.importorskip("adapter")
    for more, kind in (((), "thing"), (("person",), "person")):
        eye = SimpleNamespace(things={}, spotted=("Fabio", 0.1, 1.4, *more))
        adapter.Watcher._place(eye, [], 720)
        assert eye.things["Fabio"]["kind"] == kind
