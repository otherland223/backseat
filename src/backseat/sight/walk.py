"""Walk to a point on the floor of the picture. The mind points at it once, this loop does the rest.

It turns the hero by a calculated angle, runs, and counts the way by watching the floor. So it
knows when it is there and when the hero is stuck. It does not follow the target itself: straight
ahead, the hero hides it. After a long way the mind has to look again. Somebody who walks is followed with the
help of `people.py`, which gives a new point for each picture (`after`).

@relation(R-BODY-7, scope=file)
"""
from __future__ import annotations

import math
import time
from typing import Callable

import cv2
import numpy as np

from ..ports import Result, Status
from .camera import Camera

HALF = 0.5              # the loop works on a smaller picture, which is quicker and less noisy
PORTION = 20            # games limit how far the mouse can turn the hero in one picture,
RHYTHM = 0.025          # so portions that come faster than the pictures get lost
REACH = 0.35            # stop this far before the point, so that the hero does not run into it
SIDESTEPS = ((1, 0.5), (-1, 1.0), (1, 1.6))   # when stuck: to which side, and for how many seconds
PAST = 0.7              # after a sidestep, go so far straight on before aiming again
SPEED = 3.0             # of a running hero in a second. Only used when the floor is not clear, in the dark or in water
LONGEST = 6.0           # farther away, a small error of pointing is a large error on the floor
STRETCH = 10.0          # the same for who looks again while walking, and corrects the way
BEYOND = 4.0            # he goes so far past the point while the next answer is on its way. Walls and water stop him


def small(frame) -> np.ndarray:
    grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    grey = cv2.resize(grey, None, fx=HALF, fy=HALF, interpolation=cv2.INTER_AREA)
    # Dark rooms have little contrast, and following points needs some.
    return cv2.createCLAHE(3.0, (8, 8)).apply(grey)


def flow(old, new, points):
    """Where points of the old picture are in the new one. Checked forwards and backwards."""
    if len(points) == 0:
        return points, points
    p = points.astype(np.float32).reshape(-1, 1, 2)
    args = dict(winSize=(21, 21), maxLevel=4)
    q, ok, _ = cv2.calcOpticalFlowPyrLK(old, new, p, None, **args)
    back, ok2, _ = cv2.calcOpticalFlowPyrLK(new, old, q, None, **args)
    good = (ok.ravel() == 1) & (ok2.ravel() == 1) & (np.abs(p - back).max(axis=(1, 2)) < 1.0)
    return p.reshape(-1, 2)[good], q.reshape(-1, 2)[good]


def way(old, new, camera: Camera) -> tuple[float, float] | None:
    """How far the hero moved to the right and forward between two pictures. None when the floor is not clear."""
    h, w = old.shape
    mask = np.zeros_like(old)
    top = int((camera.horizon + 0.12 * camera.height) * HALF)
    mask[top:int(0.93 * h)] = 255
    mask[:, int(0.38 * w):int(0.62 * w)] = 0          # the hero
    p = cv2.goodFeaturesToTrack(old, 200, 0.005, 6, mask=mask)
    if p is None:
        return None
    a, b = flow(old, new, p.reshape(-1, 2))
    if len(a) < 12:
        return None
    side_before, before = camera.floor(a[:, 0] / HALF, a[:, 1] / HALF)
    side_after, after = camera.floor(b[:, 0] / HALF, b[:, 1] / HALF)
    return float(np.median(side_before - side_after)), float(np.median(before - after))


class Walk:
    """`see()` gives a picture, `forward(bool)` holds or releases the key, `turn(steps)` moves
    the mouse. `sidestep(-1, 0 or 1)` holds the key for left, none or right. `arrived(picture)` can add a sign of the game that ends the walk early."""

    def __init__(self, see: Callable, forward: Callable, turn: Callable, camera: Camera,
                 x: float, y: float, reach: float = REACH, arrived: Callable = lambda frame: False,
                 sidestep: Callable | None = None,
                 seconds: float = 12, clock=time.monotonic, endless: bool = False):
        self.see, self.forward, self.turn, self.camera = see, forward, turn, camera
        self.arrived, self.clock, self.sidestep = arrived, clock, sidestep
        self.endless, self.waits, self.steady, self.speed = endless, False, 0.0, SPEED      # endless: at the point he waits for the next one
        self.tries, self.side, self.until, self.past = 0, 0.0, 0.0, None
        self.end, self.phase, self.walked = clock() + seconds, "turn", 0.0
        self.last, self.slow_since, self.quiet = None, None, 0.0
        self.before, self.blind = None, 0.0          # the time of the last picture, and how much of the way was only guessed
        aim = camera.aim(x, y)
        self.aim = aim
        self.at, self.heading = [0.0, 0.0], 0.0      # where the hero is now, seen from the start
        if aim is None:
            return
        steps, distance = aim
        self.left = steps
        self.goal = max(0.0, distance - reach)
        self.short = self.goal > LONGEST
        self.goal = min(self.goal + BEYOND, STRETCH) if endless else min(self.goal, LONGEST)

    def cancel(self) -> None:
        self.forward(False)
        if self.sidestep:
            self.sidestep(0)

    def _moved(self, right, forward) -> None:
        s, c = math.sin(self.heading), math.cos(self.heading)
        self.at[0] += right * c + forward * s
        self.at[1] += forward * c - right * s

    def turned(self, steps: float) -> None:
        """Somebody else has turned him: the game, or a fight."""
        self.heading += 2 * math.pi * steps / self.camera.circle

    def now(self, right, forward) -> tuple[float, float]:
        """Where a place is now, that was here (to the right, forward) before the walk."""
        x, y = right - self.at[0], forward - self.at[1]
        s, c = math.sin(self.heading), math.cos(self.heading)
        return x * c - y * s, x * s + y * c

    def mark(self) -> tuple | None:
        """Remember from where a picture is taken. None while the hero turns, because then the picture is of no use."""
        steady = self.phase == "run" and not self.left and self.clock() >= self.steady
        return (*self.at, self.heading) if steady else None

    def place(self, x: float, y: float, mark: tuple) -> tuple[float, float]:
        """A point of a picture that was taken at `mark`, as a place of the whole walk."""
        right, forward = map(float, self.camera.floor(x, y))
        s, c = math.sin(mark[2]), math.cos(mark[2])
        return mark[0] + right * c + forward * s, mark[1] + forward * c - right * s

    def after(self, x: float, y: float, mark: tuple, reach: float) -> None:
        """Go to a point of a picture that was taken at `mark`, and end `reach` before it. For somebody who walks: each new
        picture of him bends the way."""
        right, forward = self.now(*self.place(x, y, mark))
        turn = math.atan2(right, forward) / (2 * math.pi)
        self.left = round(turn * self.camera.circle) if abs(turn) > 0.005 else 0      # no trembling
        self.goal, self.walked, self.side, self.past = max(0.0, min(math.hypot(right, forward) - reach, STRETCH)), 0.0, 0.0, None
        self.short, self.blind, self.tries = False, 0.0, 0

    def steer(self, x: float, y: float, mark: tuple) -> bool:
        """Go on in the direction of a point of a picture that was taken at `mark`, without stopping. The point itself is
        often behind the hero by now, so he aims BEYOND it. False when that is behind him, too."""
        right, forward = map(float, self.camera.floor(x, y))
        longer = 1 + BEYOND / max(0.1, math.hypot(right, forward))
        right, forward = right * longer, forward * longer
        s, c = math.sin(mark[2]), math.cos(mark[2])
        right, forward = self.now(mark[0] + right * c + forward * s, mark[1] + forward * c - right * s)
        distance = math.hypot(right, forward)
        if distance < 0.5 or abs(math.atan2(right, forward)) > 1.8:
            return False
        self.left = round(math.atan2(right, forward) / (2 * math.pi) * self.camera.circle)
        self.goal, self.walked, self.side, self.past, self.tries = min(distance, STRETCH), 0.0, 0.0, None, 0
        self.end = self.clock() + 12
        if self.waits:
            self.waits, self.slow_since, self.before = False, self.clock(), None
            self.forward(True)
        return True

    def _end(self, status, why) -> Result:
        self.cancel()
        return Result(status, why)

    def poll(self) -> Result | None:
        if self.aim is None:
            return self._end(Status.FAILED, "this point is not on the floor, point at the feet")
        now = self.clock()
        if now > self.end:
            return self._end(Status.TIMEOUT, "the walk took too long")
        if self.phase == "turn":
            if self.left and now < self.quiet:
                return None
            if self.left:
                step = max(-PORTION, min(PORTION, self.left))
                self.turn(step)
                self.left -= step
                self.heading += 2 * math.pi * step / self.camera.circle
                self.quiet = now + (RHYTHM if self.left else self.camera.settle)
            elif now >= self.quiet:
                self.phase = "run"
                if self.goal <= 0:
                    return self._end(Status.DONE, "the hero was there already")
                self.last, self.slow_since = small(self.see()), now
                self.forward(True)
            return None
        if self.phase == "side":
            return self._around(now)
        if self.waits:
            return None
        if self.left and now >= self.quiet:              # he turns while he runs
            step = max(-PORTION, min(PORTION, self.left))
            self.turn(step)
            self.left -= step
            self.heading += 2 * math.pi * step / self.camera.circle
            self.quiet, self.steady = now + RHYTHM, now + 0.3
        frame = self.see()
        if self.arrived(frame):
            return self._end(Status.DONE, "the game shows the target in front of the hero")
        picture = small(frame)
        moved = way(self.last, picture, self.camera)
        self.last = picture
        ahead = None if moved is None else moved[1]
        time_passed, self.before = min(0.2, now - (self.before or now)), now
        if now < self.steady:                             # in a turn the floor says nothing about the way
            ahead = self.speed * time_passed
        elif ahead is not None and 0.004 < ahead < 0.6 and time_passed > 0:
            self.speed += 0.1 * (min(ahead / time_passed, 2 * SPEED) - self.speed)      # as measured on a clear floor
        if ahead is None or not -0.05 < ahead < 0.6:      # without this he runs on and on, and does not know it
            ahead = None
            self.blind += SPEED * time_passed
        step = SPEED * time_passed if ahead is None else max(0.0, ahead)
        self.walked += step
        self._moved(0.0, step)
        if ahead is None or ahead > 0.004:
            self.slow_since = now
        if self.past is not None and self.walked >= min(self.past, self.goal):
            return self._aim_again(now)
        if self.walked >= self.goal and self.endless:
            self.waits = True
            self.forward(False)
            return None
        if self.walked >= self.goal:
            return self._end(Status.DONE, "walked a part of the way, look again" if self.short
                             else "the floor was not clear, look again" if self.blind > max(0.3, self.goal / 2)
                             else "the hero is at the point")
        if now - self.slow_since > 0.5 and self.sidestep and self.tries < len(SIDESTEPS):
            self.forward(False)
            direction, seconds = SIDESTEPS[self.tries]
            self.sidestep(direction)
            self.phase, self.until, self.past = "side", now + seconds, None
            self.tries += 1
            return None
        if now - self.slow_since > 0.7:
            return self._end(Status.FAILED, f"stuck after {self.walked:.1f} of {self.goal:.1f}")
        return None

    def _around(self, now) -> None:
        """Step to the side of what is in the way, and look in the same direction as before."""
        picture = small(self.see())
        moved = way(self.last, picture, self.camera)
        self.last = picture
        if moved is not None and abs(moved[0]) < 0.6:
            self.side += moved[0]
            self._moved(moved[0], 0.0)
        if now >= self.until:
            self.sidestep(0)
            self.phase, self.past, self.slow_since = "run", self.walked + PAST, now
            self.forward(True)

    def _aim_again(self, now) -> None:
        """The obstacle is behind the hero, so turn to the target from the new place."""
        self.forward(False)
        ahead = self.goal - self.walked
        self.left = round(math.atan2(-self.side, ahead) / (2 * math.pi) * self.camera.circle)
        self.goal, self.walked, self.side, self.past = math.hypot(self.side, ahead), 0.0, 0.0, None
        self.phase, self.quiet = "turn", now + (0 if self.left else self.camera.settle)
