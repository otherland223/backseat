"""How far was the hero turned, when nobody counted it? A game turns him by itself: to who speaks to him, and in a fight.

It compares a picture from before with one from now. What is far away moves sideways by the angle of the turn. A trail
that misses one such turn shows every remembered place in a wrong direction from then on.

@relation(R-SEE-7, scope=file)
"""
from __future__ import annotations

import math

import cv2
import numpy as np

from .camera import Camera

ENOUGH = 20             # points that agree. In tests, right answers had 34 and more, chance has about five
SMALL = 4.0             # degrees. Less than this is the error of the measurement itself


def _points(frame, camera: Camera):
    """Clear points above the floor, without the hero in the middle. Near things shift when he moves, far ones do not."""
    grey = cv2.createCLAHE(3.0, (8, 8)).apply(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    w, mask = camera.width, np.zeros_like(grey)
    mask[int(0.03 * camera.height):int(camera.horizon + 0.22 * camera.height)] = 255
    mask[int(0.28 * camera.height):, int(0.42 * w):int(0.58 * w)] = 0
    return cv2.SIFT_create(3000).detectAndCompute(grey, mask)


def turn_between(before, after, camera: Camera) -> tuple[float, int] | None:
    """Degrees to the right from one picture to the other, and how many points say so. None when the pictures have too little in common."""
    (a, da), (b, db) = _points(before, camera), _points(after, camera)
    if da is None or db is None or len(db) < 2:
        return None
    angle = lambda p: math.degrees(math.atan((p[0] - camera.width / 2) / camera.focal))
    turns = [angle(a[m[0].queryIdx].pt) - angle(b[m[0].trainIdx].pt) for m in cv2.BFMatcher().knnMatch(da, db, k=2)
             if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
    if not turns:
        return None
    count, edges = np.histogram(turns, bins=np.arange(-110, 111, 2))
    at = edges[count.argmax()]
    agree = [t for t in turns if at - 2 <= t <= at + 4]
    return (float(np.median(agree)), len(agree)) if len(agree) >= ENOUGH else None


class Compass:
    """`keep()` before the game may turn him, `counted()` for each turn that the program makes, `missing()` afterwards."""

    def __init__(self, camera: Camera):
        self.camera, self.then, self.steps = camera, None, 0.0

    def keep(self, frame) -> None:
        self.then, self.steps = frame.copy(), 0.0

    def counted(self, steps: float) -> None:
        self.steps += steps

    def missing(self, frame, looked: float = 0.0) -> tuple[float, int] | None:
        """Steps of the mouse that were turned and not counted, and how sure it is. `looked`: he has turned his head so far
        since, only to see something that he knows. None when nothing in the picture is known."""
        if self.then is None or (found := turn_between(self.then, frame, self.camera)) is None:
            return None
        whole = self.camera.circle
        left = (found[0] / 360 * whole - self.steps - looked + whole / 2) % whole - whole / 2
        return (left if abs(left) > SMALL / 360 * whole else 0.0), found[1]
