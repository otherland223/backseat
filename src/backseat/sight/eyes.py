"""Claude looks at one picture and answers in a fixed form, through `claude -p`.

@relation(R-SEE-3, scope=file)
"""
from __future__ import annotations

import base64
import tempfile

import cv2

from ..claude_cli import ask

THINGS = {
    "type": "object", "additionalProperties": False, "required": ["scene", "things"],
    "properties": {
        "scene": {"type": "string"},
        "things": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["name", "kind", "floor_x", "floor_y", "sure"],
            "properties": {"name": {"type": "string"},
                           "kind": {"enum": ["person", "animal", "door", "thing", "way"]},
                           "floor_x": {"type": "integer"}, "floor_y": {"type": "integer"},
                           "sure": {"type": "boolean"}}}}}}
LOOK = """\
This is a picture of a video game, {w} x {h} pixels, x to the right and y down. The camera is behind
the hero, who stands in the middle at the bottom. Do not list the hero: somebody whom you see from behind
in the middle is always the hero, also when he swims, kneels or lies.
List what the hero could walk to: people, animals, doors, ways and useful things, the clearest first,
at most 10. Name each by its looks, in a few words, not by its place, because the hero moves:
"young man, dark jacket, black hair". A way: list each direction in which he could go on, and point far along it,
not at his feet. floor_x and floor_y: the
pixel where it touches the floor, on the side near the hero. For a person: between the feet.
sure: false when you cannot see where it touches the floor. Describe only what you see."""


class Eyes:
    def __init__(self, model: str = "claude-haiku-5-5", timeout: int = 90, effort: str = "low"):
        # Without a low effort, more than half of the time goes into thinking that nobody sees.
        self.model, self.timeout, self.effort, self.calls = model, timeout, effort, []
        self.cwd = tempfile.mkdtemp(prefix="backseat-eyes-")

    def ask(self, frame, question: str, schema: dict) -> dict:
        ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(jpg.tobytes()).decode()}},
                   {"type": "text", "text": question}]
        answer, cost = ask("You are the eyes of a player of a video game. Answer at once.", content, schema,
                           self.model, self.effort, self.cwd, self.timeout)
        self.calls.append(cost)
        return answer

    def look(self, frame) -> dict:
        h, w = frame.shape[:2]
        return self.ask(frame, LOOK.format(w=w, h=h), THINGS)
