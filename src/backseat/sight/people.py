"""Keeps an eye on people while the language model thinks, and while the hero walks.

The language model says who is meant, and this takes it seconds. Until then somebody who walks is gone.
A small trained model on this computer finds all people in a picture in a few hundredths of a second. It does not know
who they are, but it can say where the one went who stood at a point of an earlier picture.

@relation(R-BODY-7, scope=file)
"""
from __future__ import annotations

import hashlib
import math
import pathlib
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable

import numpy as np

from ..ports import Result, Status

MODEL = pathlib.Path.home() / ".cache" / "backseat" / "yolox_s.onnx"
SOURCE = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx"      # Apache 2.0, 36 MB
SUM = "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063"
SIZE = 640
LOW = 0.15              # a doubtful one is no harm: who is followed is known by the place
RHYTHM = 0.15           # seconds between two pictures while the hero stands
CHASE = 20.0            # seconds that he goes after somebody who walks, before he looks again
LOST = 2.0              # seconds without a sign of somebody, then the last place says nothing any more


@dataclass
class Person:
    """Somebody in a picture: the middle of the feet, and how high the body is, in pixels."""
    x: float
    y: float
    high: float
    sure: float = 1.0


class Finder:
    """Finds the people in a picture. Needs the package onnxruntime and the file of the model."""

    def __init__(self, path: pathlib.Path = MODEL, threads: int = 4):
        import onnxruntime
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self._run = onnxruntime.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self._input = self._run.get_inputs()[0].name
        cells, steps = [], []
        for step in (8, 16, 32):
            n = SIZE // step
            y, x = np.mgrid[:n, :n]
            cells.append(np.stack([x.ravel(), y.ravel()], 1))
            steps.append(np.full((n * n, 1), step))
        self._cells, self._steps = np.concatenate(cells), np.concatenate(steps)

    def __call__(self, picture) -> list[Person]:
        import cv2
        h, w = picture.shape[:2]
        scale = min(SIZE / h, SIZE / w)
        part = cv2.resize(picture, (round(w * scale), round(h * scale)))
        canvas = np.full((SIZE, SIZE, 3), 114, np.uint8)
        canvas[:part.shape[0], :part.shape[1]] = part
        out = self._run.run(None, {self._input: canvas.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
        sure = out[:, 4] * out[:, 5]                       # the first of its kinds is a person
        good = sure > LOW
        middle = ((out[:, :2] + self._cells) * self._steps)[good] / scale
        size = (np.exp(out[:, 2:4]) * self._steps)[good] / scale
        boxes = np.concatenate([middle - size / 2, size], 1)
        keep = np.array(cv2.dnn.NMSBoxes(boxes.tolist(), sure[good].tolist(), LOW, 0.5)).ravel()
        return [Person(float(boxes[i, 0] + boxes[i, 2] / 2), float(boxes[i, 1] + boxes[i, 3]), float(boxes[i, 3]), float(sure[good][i]))
                for i in keep]


def near(people: list[Person], x: float, y: float) -> Person | None:
    """Who stands at this point of the picture. Whoever pointed at it did not hit the feet exactly."""
    def away(p):
        return math.hypot((p.x - x) / max(25, 0.35 * p.high), (p.y - y) / max(25, 0.3 * p.high))
    best = min(people, key=away, default=None)
    return best if best and away(best) < 1 else None


def same(people: list[Person], old: Person) -> Person | None:
    """The one who was `old` a moment ago. The hero stands still, so nobody is far from where he was."""
    def away(p):
        return math.hypot(p.x - old.x, p.y - old.y) / max(12, 0.3 * old.high) + abs(math.log(p.high / old.high))
    best = min(people, key=away, default=None)
    return best if best and away(best) < 1 else None


class Crowd:
    """Watches all people from one picture on, as long as the hero does not move."""

    def __init__(self, see: Callable, find: Callable, clock=time.monotonic):
        self.see, self.find, self.clock = see, find, clock
        self._lock, self._stands = threading.Lock(), threading.Event()
        self._all: list[list] = []                         # of each one: at first, now, when seen
        self._round = 0

    def start(self) -> Crowd:
        threading.Thread(target=self._watch, daemon=True).start()
        return self

    def begin(self, picture) -> None:
        """The hero stands, and somebody will point at people in this picture later."""
        people, now = self.find(picture), self.clock()
        with self._lock:
            self._all = [[p, p, now] for p in people]
            self._round += 1
        self._stands.set()

    def end(self) -> None:
        """The hero moves, so the same place in the picture is another place now."""
        self._stands.clear()
        with self._lock:
            self._all = []
            self._round += 1

    def look(self) -> None:
        turn = self._round
        people, now = self.find(self.see()), self.clock()
        with self._lock:
            if turn != self._round:                        # he has moved while this was looking
                return
            for one in sorted(self._all, key=lambda o: -o[2]):
                if now - one[2] < LOST and (p := same(people, one[1])):
                    one[1], one[2] = p, now
                    people.remove(p)

    def now(self, x: float, y: float) -> Person | None:
        """Where he is now who stood at this point of the first picture. None: nobody was found there, or he was lost."""
        with self._lock:
            first = near([o[0] for o in self._all], x, y)
            one = next((o for o in self._all if o[0] is first), None)
            return one[1] if one and self.clock() - one[2] < LOST else None

    def _watch(self) -> None:
        while True:
            self._stands.wait()
            self.look()
            time.sleep(RHYTHM)


class After:
    """A walk after somebody who may walk himself. Between two steps a quick eye looks where he is now, and bends the way."""
    THERE = "the hero is beside"

    def __init__(self, step, crowd, see, point, reach, clock=time.monotonic, later=None):
        self.step, self.find, self.see, self.reach, self.clock = step, crowd.find, see, reach, clock
        crowd.end()
        self.goes_to = step.place(*point, (0.0, 0.0, 0.0))
        self.end, self.seen, self.next, self.signs = clock() + CHASE, clock(), 0.0, 0
        self.pool = None if later else ThreadPoolExecutor(1)       # he does not stand still while this looks
        self.later, self.job = later or self.pool.submit, None

    def __getattr__(self, name):
        return getattr(self.step, name)

    def poll(self):
        now, step = self.clock(), self.step
        if self.job and self.job[0].done():
            (job, mark), self.job = self.job, None
            self._bend(job.result(), mark, now)
        elif self.job is None and now >= self.next and (mark := step.mark()):
            self.job, self.next = (self.later(self.find, self.see()), mark), now + 0.12
        step.end = self.end
        r = step.poll()
        if r is not None:
            if self.pool:
                self.pool.shutdown(wait=False)
            if r.status is Status.DONE and self.signs and now - self.seen < 1.5:
                return Result(Status.DONE, f"{self.THERE} the one he went after")
        return r

    def _bend(self, people, mark, now):
        """Which of them is the one: nobody gets far in a part of a second, so the place tells it."""
        places = [(math.dist(at := self.step.place(p.x, p.y, mark), self.goes_to), at, p) for p in people if p.y > self.step.camera.horizon + 12]
        away = math.dist(self.goes_to, mark[:2])
        allowed = 0.5 + 1.5 * (now - self.seen) + 0.25 * away
        if places and (best := min(places, key=lambda x: x[0]))[0] < allowed:
            _, self.goes_to, p = best
            self.seen, self.signs = now, self.signs + 1
            self.step.after(p.x, p.y, mark, self.reach)


def fetch(path: pathlib.Path = MODEL) -> pathlib.Path:
    """Loads the file of the model once, and checks that it is the right one."""
    from urllib.request import urlopen
    data = urlopen(SOURCE, timeout=60).read()
    if hashlib.sha256(data).hexdigest() != SUM:
        raise ValueError("the file of the model is not the expected one, so it was not kept")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def crowd(see: Callable, prepare: Callable = lambda f: f, counts: Callable = lambda p: True) -> Crowd | None:
    """None when the package or the file of the model is missing. Then people are only seen when the language model looks."""
    try:
        finder = Finder() if MODEL.exists() else None
    except ImportError:
        return None
    return Crowd(see, lambda f: [p for p in finder(prepare(f)) if counts(p)]).start() if finder else None


if __name__ == "__main__":
    print(fetch())
