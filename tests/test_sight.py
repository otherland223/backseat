"""The walk by sight on a drawn floor, without a game."""
import math
import pathlib

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from backseat.ports import Status  # noqa: E402
from backseat.sight.camera import Camera  # noqa: E402
from backseat.sight.walk import PORTION, Walk  # noqa: E402

CAMERA = Camera(640, 360, focal=268, horizon=131, feet=378, circle=2000, settle=0.1)


class Floor:
    """A flat floor with a pattern. The hero stands at `at` and looks to `angle`."""
    def __init__(self, wall=99.0):
        noise = np.random.default_rng(1).integers(0, 255, (256, 256), np.uint8)
        self.pattern = cv2.resize(noise, (2048, 2048), interpolation=cv2.INTER_CUBIC)
        self.at, self.angle, self.running, self.time, self.wall = np.zeros(2), 0.0, False, 0.0, wall
        self.box, self.strafing, self.turned = None, 0, -1.0
        self.x, self.y = np.meshgrid(np.arange(640), np.arange(360))

    def see(self):
        self.time += 0.02
        s, c = math.sin(self.angle), math.cos(self.angle)
        for on, step in ((self.running, (s, c)), (self.strafing, (self.strafing * c, -self.strafing * s))):
            to = self.at + 0.03 * np.array(step)
            blocked = self.box and self.box[0] < to[0] < self.box[1] and self.box[2] < to[1] < self.box[3]
            if on and np.hypot(*to) < self.wall and not blocked:
                self.at = to
        right, forward = CAMERA.floor(self.x, self.y)
        c, s = math.cos(self.angle), math.sin(self.angle)
        wx, wy = self.at[0] + right * c + forward * s, self.at[1] - right * s + forward * c
        u, v = ((wx * 120) % 2047).astype(np.float32), ((wy * 120) % 2047).astype(np.float32)
        picture = cv2.remap(self.pattern, u, v, cv2.INTER_LINEAR)
        picture[self.y < CAMERA.horizon + 20] = 90
        picture[100:, 260:380] = 40              # the hero
        return cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR)

    def forward(self, on): self.running = on
    def sidestep(self, d): self.strafing = d

    def turn(self, steps):
        # Like a real game: what comes too fast is lost
        assert abs(steps) <= PORTION
        if self.time - self.turned >= 0.02:
            self.angle += 2 * math.pi * steps / CAMERA.circle
        self.turned = self.time

    def clock(self):
        self.time += 0.005
        return self.time


def walk(floor, right, forward, **kw):
    x, y = CAMERA.picture(right, forward)
    w = Walk(floor.see, floor.forward, floor.turn, CAMERA, float(x), float(y), clock=floor.clock, **kw)
    while (r := w.poll()) is None:
        pass
    return r


def test_picture_and_floor_fit_together():
    """@relation(R-BODY-7, scope=function)"""
    x, y = CAMERA.picture(1.5, 2.0)
    assert np.allclose(CAMERA.floor(x, y), (1.5, 2.0))
    steps, distance = CAMERA.aim(*map(float, CAMERA.picture(1.0, 1.0)))
    assert steps == 250 and distance == pytest.approx(math.sqrt(2))
    assert CAMERA.aim(320, 100) is None
    steps, distance = CAMERA.aim(*map(float, CAMERA.picture(0.6, -0.1)))      # beside the hero, below the picture
    assert 500 < steps < 600 and distance == pytest.approx(math.hypot(0.6, 0.1))
    assert np.allclose(CAMERA.after_turn(1.0, 1.0, 250), (0, math.sqrt(2)))


@pytest.mark.parametrize("right, forward", [(1.2, 0.8), (-1.0, 2.0), (0.0, 2.5), (1.5, 0.3)])
def test_walks_to_a_point(right, forward):
    """@relation(R-BODY-7, scope=function)"""
    floor = Floor()
    assert walk(floor, right, forward).status is Status.DONE and not floor.running
    assert np.hypot(*(floor.at - (right, forward))) < 0.55       # it stops a little before


def test_does_not_run_on_when_the_floor_cannot_be_seen():
    """@relation(R-BODY-7, scope=function)"""
    floor = Floor()
    see = floor.see
    floor.see = lambda: see() // 255                     # night, or open water: nothing to follow
    r = walk(floor, 0.0, 1.0)
    assert r.status is Status.DONE and "look again" in r.reason and not floor.running
    assert np.hypot(*floor.at) < 1.0                     # before, he ran until the time was over


def test_notices_a_wall():
    """@relation(R-BODY-7, scope=function)"""
    floor = Floor(wall=1.0)
    r = walk(floor, 0.0, 3.0)
    assert r.status is Status.FAILED and "stuck" in r.reason and not floor.running


@pytest.mark.parametrize("box", [(-2.0, 0.3, 0.8, 1.2), (-0.3, 2.0, 0.8, 1.2)])
def test_goes_around_an_obstacle(box):
    """@relation(R-BODY-7, scope=function)"""
    floor = Floor()
    floor.box = box
    assert walk(floor, 0.0, 2.5, sidestep=floor.sidestep).status is Status.DONE
    assert np.hypot(*(floor.at - (0.0, 2.5))) < 0.7 and not floor.strafing


def test_a_point_in_the_air_is_refused():
    """@relation(R-BODY-7, scope=function)"""
    floor = Floor()
    w = Walk(floor.see, floor.forward, floor.turn, CAMERA, 300, 50, clock=floor.clock)
    assert w.poll().status is Status.FAILED and not floor.running


def test_remembers_where_a_place_is_after_the_walk():
    """@relation(R-BODY-8, scope=function)"""
    floor = Floor()
    x, y = CAMERA.picture(1.0, 1.0)
    w = Walk(floor.see, floor.forward, floor.turn, CAMERA, float(x), float(y), clock=floor.clock)
    while w.poll() is None:
        pass
    right, forward = w.now(2.0, 0.0)
    c, s = math.cos(floor.angle), math.sin(floor.angle)
    dx, dy = 2.0 - floor.at[0], -floor.at[1]
    assert np.allclose((right, forward), (dx * c - dy * s, dx * s + dy * c), atol=0.12)


def test_the_game_scripts_can_be_read():
    """They need a running game, so the other tests do not load them.

    @relation(R-BODY-7, scope=function)
    """
    root = pathlib.Path(__file__).parents[1]
    files = [*root.glob("games/**/*.py")]
    assert files
    for f in files:
        compile(f.read_text(), str(f), "exec")


def test_bends_the_way_without_stopping():
    """@relation(R-BODY-7, scope=function)"""
    floor = Floor()
    x, y = CAMERA.picture(0.0, 3.0)
    w = Walk(floor.see, floor.forward, floor.turn, CAMERA, float(x), float(y), clock=floor.clock, endless=True)
    assert w.mark() is None                              # he still turns
    while w.walked < 1.0:
        assert w.poll() is None
    mark = w.mark()
    while w.walked < 1.6:                                # the answer comes later, and he has gone on
        assert w.poll() is None
    assert floor.running and w.steer(*map(float, CAMERA.picture(1.0, 2.0)), mark)
    nearest = 9.0
    while not w.waits:                                   # he passes the point, and waits a little behind it
        assert w.poll() is None and (floor.running or w.waits)
        nearest = min(nearest, np.hypot(*(floor.at - (1.0, mark[1] + 2.0))))
    assert nearest < 0.7 and not floor.running
    assert not w.steer(*map(float, CAMERA.picture(0.0, 0.5)), (0.0, -9.0, 0.0))      # this point is behind him by now


def test_a_trail_knows_where_places_lie_and_when_he_was_here_before():
    """@relation(R-SEE-7, scope=function)"""
    import json
    import math

    from backseat.sight.camera import Camera
    from backseat.sight.trail import Trail, direction
    cam, t = Camera(1280, 720, focal=536, horizon=263, feet=756, circle=2068), Trail()
    straight = lambda d: (lambda r, f: (r, f - d))            # after a walk straight on, a place is so much nearer
    t.mark("where the game was saved")
    assert dict(t.facts()) == {"trail.steps_walked": 0, "trail.where the game was saved": "here"}
    t.walked(straight(20), 20)
    assert dict(t.facts())["trail.where the game was saved"] == "about 60 steps behind"
    t.turned(cam, cam.circle / 4)                                  # he turns to the right, so it lies to the right now
    assert dict(t.facts())["trail.where the game was saved"] == "about 60 steps to the right"
    t.mark("the camp")
    for _ in range(3):                                             # around a square, back to the start
        t.turned(cam, cam.circle / 4)
        t.walked(straight(20), 20)
    facts = dict(t.facts())
    assert facts["trail.steps_walked"] == 240 and facts["trail.the camp"] == "about 60 steps to the right"
    assert "trail.been_here_before" not in facts
    t.turned(cam, cam.circle / 4)
    t.walked(straight(20), 20)
    facts = dict(t.facts())
    assert facts["trail.the camp"] == "here" and facts["trail.been_here_before"].startswith("yes, about 2")
    kept = json.loads(json.dumps(t.snapshot()))
    t.walked(straight(30), 30)
    t.restore(kept)
    assert dict(t.facts()) == facts
    assert [direction(*p) for p in ((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, 0))] == \
        ["ahead", "ahead to the right", "to the right", "behind to the right", "behind", "to the left"]
    for i in range(10):
        t.mark(f"place {i}")
    assert len(t.places) == 10 and "the camp" not in t.places and math.isclose(t.far, 100)


def test_what_does_not_react_twice_is_given_up():
    """@relation(R-BODY-13, scope=function)"""
    from backseat.ports import Result, Status
    from backseat.sight.approach import Spot, approach
    acts = []

    def find():
        return Spot(True, 600, 500, label="Darryl", on_target=True)
        yield

    def walk(x, y, passing):
        return Result(Status.DONE, "the hero was there already")
        yield

    def act(spot):
        acts.append(spot.label)
        return None
        yield
    g = approach(find, walk, act, tries=7, patience=7)
    try:
        while True:
            next(g)
    except StopIteration as end:
        r = end.value
    assert r.status is Status.FAILED and acts == ["Darryl"] * 2 and "Darryl does not react, tried twice" in r.reason


def test_after_loading_he_still_knows_where_he_found_somebody():
    """@relation(R-SEE-7, scope=function)"""
    from backseat.sight.camera import Camera
    from backseat.sight.trail import Trail
    cam, t = Camera(1280, 720, focal=536, horizon=263, feet=756, circle=2068), Trail()
    straight = lambda d: (lambda r, f: (r, f - d))
    t.turned(cam, 300)
    t.walked(straight(10), 10)
    t.saved()
    t.turned(cam, cam.circle / 4)                                  # to the right, and there he meets Fabio
    t.walked(straight(20), 20)
    t.mark("where he met Fabio")
    t.turned(cam, 700)
    t.walked(straight(33), 33)                                     # he goes on and dies
    assert t.loaded() and dict(t.facts())["trail.where he met Fabio"] == "about 60 steps to the right"
    assert t.far == 10 and all(far <= 10 for *_, far in t.path)
    t.turned(cam, cam.circle / 4)
    assert dict(t.facts())["trail.where he met Fabio"] == "about 60 steps ahead"
    assert not t.loaded("another")


def test_the_trail_tells_where_each_way_led():
    """@relation(R-SEE-7, scope=function)"""
    import json

    from backseat.sight.camera import Camera
    from backseat.sight.trail import Trail
    cam, t = Camera(1280, 720, focal=536, horizon=263, feet=756, circle=2068), Trail()
    straight = lambda d: (lambda r, f: (r, f - d))
    t.saved()
    assert "trail.ways_taken" not in dict(t.facts())
    t.sets_out("dark path")
    t.walked(straight(20), 20)
    t.arrived("water ends the way", ["reeds", "a lake"])
    told = dict(t.facts())["trail.ways_taken"]
    assert told == ["dark path: from about 60 steps behind, 60 steps to here. End: water ends the way. Seen there: reeds, a lake."]
    again = Trail()
    again.restore(json.loads(json.dumps(t.snapshot())))
    assert again.facts() == t.facts()
    t.turned(cam, cam.circle / 2)
    assert dict(t.facts())["trail.ways_taken"][0].startswith("dark path: from about 60 steps ahead, 60 steps to here")
    t.loaded()                                                     # back at the save he still knows where this way led
    assert dict(t.facts())["trail.ways_taken"][0].startswith("dark path: from here, 60 steps to about 60 steps ahead")
    for i in range(20):
        t.sets_out(f"way {i}")
        t.arrived("it does not go on")
    assert len(dict(t.facts())["trail.ways_taken"]) == Trail.KEPT
