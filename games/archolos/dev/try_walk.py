"""Try the walk by sight: python games/archolos/dev/try_walk.py X Y [--name out]. X, Y: a point on the floor."""
import argparse
import pathlib
import sys
import time

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).parents[3]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "games")]
from screen import Screen  # noqa: E402

from backseat.sight.camera import Camera  # noqa: E402
from backseat.sight.walk import Walk  # noqa: E402

CAMERA = Camera(1280, 720, focal=536, horizon=263, feet=756, circle=2068)   # Archolos, 1280x720


def walk(s, x, y, picture=None):
    w = Walk(s.frame, lambda on: s._key("w", on), s.nudge, CAMERA, x, y)
    print("steps, distance:", w.aim)
    first = s.frame(); cv2.circle(first, (int(x), int(y)), 14, (0, 255, 0), 3)
    shots, start, next_shot, n = [first], time.monotonic(), 0.4, 0
    try:
        while (r := w.poll()) is None:
            n += 1
            if time.monotonic() - start > next_shot:
                shots.append(s.frame()); next_shot += 0.4
            time.sleep(0.016)
    finally:
        w.cancel()
    took = time.monotonic() - start
    time.sleep(0.6)
    shots.append(s.frame())
    print(f"{r.status.value} | {r.reason} | walked {w.walked:.2f} in {took:.1f} s, {n / took:.0f} looks a second")
    if picture:
        if len(shots) > 9:
            shots = [shots[i] for i in np.linspace(0, len(shots) - 1, 9).astype(int)]
        shots = [cv2.resize(f, None, fx=0.45, fy=0.45) for f in shots]
        while len(shots) % 3:
            shots.append(np.zeros_like(shots[0]))
        cv2.imwrite(picture, np.vstack([np.hstack(shots[i:i + 3]) for i in range(0, len(shots), 3)]))
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("x", type=float); p.add_argument("y", type=float); p.add_argument("--name", default="walk")
    a = p.parse_args()
    walk(Screen(), a.x, a.y, str(ROOT / "runs" / f"{a.name}.png"))
