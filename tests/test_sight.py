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
