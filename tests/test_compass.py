"""The sense of place stays true when the game turns the hero by itself."""
import math

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from backseat.sight.camera import Camera  # noqa: E402
from backseat.sight.compass import Compass, turn_between  # noqa: E402
from backseat.sight.trail import Trail  # noqa: E402
from backseat.sight.walk import Walk  # noqa: E402

CAMERA = Camera(1280, 720, focal=536, horizon=263, feet=756, circle=2038)


def view(degrees: float) -> np.ndarray:
    """A world that is painted far away on a round wall, seen in this direction."""
    draw = np.random.default_rng(3)
    wall = cv2.resize(draw.integers(0, 255, (60, 600, 3), dtype=np.uint8), (3600, 720), interpolation=cv2.INTER_CUBIC)
    x = (np.degrees(np.arctan((np.arange(1280) - 640) / CAMERA.focal)) + degrees + 180) * 10
    return cv2.remap(wall, np.tile(x.astype(np.float32), (720, 1)), np.repeat(np.arange(720, dtype=np.float32)[:, None], 1280, 1), cv2.INTER_LINEAR)


def test_a_turn_that_nobody_counted_is_measured():
    """@relation(R-SEE-7, scope=function)"""
    for turn in (-40, 12, 35):
        degrees, points = turn_between(view(0), view(turn), CAMERA)
        assert abs(degrees - turn) < 2 and points > 20
    compass = Compass(CAMERA)
    assert compass.missing(view(0)) is None                         # nothing to compare with
    compass.keep(view(0))
    compass.counted(20 / 360 * CAMERA.circle)
    assert compass.missing(view(20))[0] == 0                        # all of it was counted
    assert abs(compass.missing(view(50))[0] - 30 / 360 * CAMERA.circle) < 15
    assert turn_between(view(0), np.zeros((720, 1280, 3), np.uint8), CAMERA) is None


def test_a_place_stays_where_it_is_when_the_game_turns_him_in_a_walk():
    """@relation(R-SEE-7, scope=function)"""
    trail = Trail()
    trail.mark("the cave")
    walk = Walk(lambda: None, lambda on: None, lambda n: None, CAMERA, 640, 400)
    walk._moved(0.0, 10.0)
    walk.turned(CAMERA.circle / 4)                                  # after the walk he is turned to the right
    trail.walked(walk.now, 10.0)
    right, forward = trail.places["the cave"]
    assert abs(right - 10) < 0.1 and abs(forward) < 0.1 and math.isclose(math.hypot(right, forward), 10, rel_tol=0.01)


def test_a_turn_without_a_step_counts():
    """@relation(R-SEE-7, scope=function)"""
    trail = Trail()
    trail.mark("the cave")
    trail.walked(lambda right, forward: (right, forward - 10), 10.0)
    walk = Walk(lambda: None, lambda on: None, lambda n: None, CAMERA, 640, 700)
    walk.turned(CAMERA.circle / 2)                                  # he stood there already, and only turned to it
    trail.walked(walk.now, 0.0)
    assert trail.facts()[1] == ("trail.the cave", "about 30 steps ahead")


def test_after_a_long_way_he_says_that_he_lost_his_bearings():
    """@relation(R-SEE-7, scope=function)"""
    trail = Trail()
    trail.mark("the cave")
    trail.walked(lambda right, forward: (right, forward - 30), 30.0)
    assert dict(trail.facts())["trail.the cave"] == "about 90 steps behind"
    trail.walked(lambda right, forward: (right, forward - 30), 30.0)
    assert dict(trail.facts())["trail.the cave"] == "not known any more, he walked 180 steps since then"
    again = Trail()
    again.restore(trail.snapshot())
    assert again.facts() == trail.facts()
