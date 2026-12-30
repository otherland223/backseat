"""Encoders that work from a picture of the screen. They know no game.

A new encoder is a class with a name and `encode`, and one line in ENCODERS. Then `--encoder NAME` uses it,
alone or beside others.

@relation(R-STUDY-8, scope=file)
"""
from __future__ import annotations

from typing import Callable

import cv2

from ..ports import Encoder, Observation
from .eyes import LOOK, THINGS


def where(camera, thing: dict) -> dict | None:
    """How far away a thing is and in which direction, or None when its point is not on the floor."""
    aim = camera.aim(thing["floor_x"], thing["floor_y"])
    return aim and {"kind": thing["kind"], "steps_away": round(aim[1] * 3), "degrees_right": round(aim[0] / camera.circle * 360)}


class Description:
    """A model looks at the picture and says in words what the place is like and what the hero could walk to."""
    name, names_targets, needs_floor = "description", True, True

    def __init__(self, eyes, camera, prepare: Callable = lambda f: f, more: str = ""):
        self.eyes, self.camera, self.prepare, self.more = eyes, camera, prepare, more

    def encode(self, frame) -> Observation:
        h, w = frame.shape[:2]
        a = self.eyes.ask(self.prepare(frame), LOOK.format(w=w, h=h) + self.more, THINGS)
        facts, targets = [("place.looks_like", a["scene"])], {}
        for t in a["things"]:
            if t["floor_y"] < h and (fact := where(self.camera, t)):
                targets[t["name"][:60]] = t
                facts.append((f"thing.{t['name'][:60]}", fact))
        return Observation(self.name, tuple(facts), targets)


class Picture:
    """The picture itself, for a mind that can see."""
    name, names_targets, needs_floor = "picture", False, False

    def __init__(self, eyes=None, camera=None, prepare: Callable = lambda f: f, more: str = "", quality: int = 85):
        self.prepare, self.quality = prepare, quality

    def encode(self, frame) -> Observation:
        ok, jpg = cv2.imencode(".jpg", self.prepare(frame), [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        return Observation(self.name, picture=jpg.tobytes())


ENCODERS: dict[str, Callable[..., Encoder]] = {e.name: e for e in (Description, Picture)}


def build(names, **parts) -> list[Encoder]:
    """The encoders with these names, in this order. `parts`: what the game adapter has for them."""
    unknown = [n for n in names if n not in ENCODERS]
    if unknown:
        raise ValueError(f"no encoder is called {', '.join(unknown)}. There are: {', '.join(ENCODERS)}")
    return [ENCODERS[n](**parts) for n in dict.fromkeys(names)]
