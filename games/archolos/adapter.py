"""Archolos through the screen and the keyboard. Nothing is read from the memory of the game.

@relation(R-SEE-3, R-SEE-4, R-SEE-5, R-SEE-7, R-BODY-4, R-BODY-6, R-BODY-7, R-BODY-8, R-BODY-12, R-BODY-13, scope=file)
"""
from __future__ import annotations

import json
import difflib
import math
import pathlib
import re
import sys
import time
from dataclasses import replace
from difflib import SequenceMatcher
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "games")]
from screen import Screen  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from bag import LEFT, Bag, things_in  # noqa: E402
from fight import fight as brawl  # noqa: E402
from fight import foe, is_beast, name_over  # noqa: E402

from backseat.body import fits  # noqa: E402
from backseat.ports import Access, Command, Event, Fact, ModelError, Result, Status  # noqa: E402
from backseat.sight.approach import Spot, approach, pick, selected, sure  # noqa: E402
from backseat.sight.camera import Camera  # noqa: E402
from backseat.sight.compass import Compass  # noqa: E402
from backseat.sight.trail import Trail  # noqa: E402
from backseat.sight.encoders import ENCODERS, build, where  # noqa: E402
from backseat.sight.eyes import Eyes  # noqa: E402
from backseat.sight.letters import letters, spans  # noqa: E402
from backseat.sight.people import After, crowd  # noqa: E402
from backseat.sight.walk import PORTION, RHYTHM, Walk  # noqa: E402

P = Access.PLAYER
GROUND = 660            # so low in the picture are the names of things on the ground
BEGAN = "where the game was saved"
FAR = 40.0             # so far along a way, then the mind decides again
LEGS = 8                # parts of a way that are followed without a new decision
CAMERA = Camera(1280, 720, focal=536, horizon=263, feet=756, circle=2038)
LINES = {"type": "object", "additionalProperties": False, "required": ["lines"], "properties": {
    "lines": {"type": "array", "items": {"type": "object", "additionalProperties": False,
              "required": ["speaker", "text"],
              "properties": {"speaker": {"type": "string"}, "text": {"type": "string"}}}}}}
CHOICES = {"type": "object", "additionalProperties": False, "required": ["choices"],
           "properties": {"choices": {"type": "array", "items": {"type": "string"}}}}
QUEST = {"type": "object", "additionalProperties": False, "required": ["title", "notes"],
         "properties": {"title": {"type": "string"}, "notes": {"type": "array", "items": {"type": "string"}}}}

INT, TEXT = {"type": "integer"}, {"type": "string"}
FIND = {"type": "object", "additionalProperties": False,
        "required": ["candidates", "label", "label_kind", "label_over", "message", "free_way", "first_x", "first_y"],
        "properties": {"candidates": {"type": "array", "items": {
                           "type": "object", "additionalProperties": False,
                           "required": ["what", "floor_x", "floor_y", "looks_like_target"],
                           "properties": {"what": TEXT, "floor_x": INT, "floor_y": INT, "looks_like_target": INT}}},
                       "label": TEXT, "label_kind": {"enum": ["person", "animal", "thing", "none"]}, "label_over": INT, "message": TEXT, "free_way": {"type": "boolean"},
                       "first_x": INT, "first_y": INT}}
NEXT = {"type": "object", "additionalProperties": False, "required": ["goes_on", "x", "y", "new", "new_x", "new_y"],
        "properties": {"goes_on": {"type": "boolean"}, "x": INT, "y": INT, "new": TEXT, "new_x": INT, "new_y": INT}}
NEXT_SEARCH = {"type": "object", "additionalProperties": False, "required": ["found", *NEXT["required"]],
               "properties": {"found": {"type": "boolean"}, **NEXT["properties"]}}
LOOKS_FOR = """
He is looking for: {look_for}. found: true only when exactly this is in the picture, also far away. Be strict: something like
it is not enough. new: when it is found, what it is. Else one thing or place that tells where he is, in up to eight words."""
TRAP = 30.0             # seconds. Who dies so soon after a save was saved in the middle of a danger
WITH = 120.0            # seconds that he goes with somebody, before the mind decides again
UNKNOWN = ". What he looks like is not known, so looks_like_target is 5 for each living person who could have this name"
BACK = 0.5              # so far he gets with a step back
FAR_SEARCH = 120.0      # a search goes on for so long, past all that is not looked for
ONWARD = """\
Picture of a video game, 1280 x 720 pixels, x to the right and y down. The camera is behind the hero, who stands
in the middle at the bottom. He follows this way: {target}. He wants to get far, not to look at each stone.
{point}
new: a person, an animal, a building, an entrance or an object to take that is worth a stop, in up to eight words.
Never the hero himself, Marvin. Empty when there is none, or when it is one of these, which he knows already: {known}.
new_x, new_y: where this stands or lies on the ground. 0 when new is empty."""
ON_LAND = """x, y: the farthest point on the ground that he can walk to from here in a straight line, along this way or where it
leads on. On dry ground, not in water (at night water is a wide flat surface, pale or blue, with ripples or specks), not on a wall, with nothing big in between. Not right at his feet: y is less
than 560 when the ground is free. goes_on: false when there is no such point, because a wall, water or a drop ends the way."""
SWIMS = """He swims, and has to get out of the water. x, y: the nearest place at the edge of the water where the ground is flat
and he can climb out, not a steep rock. goes_on: false when no such place is in the picture."""
WHERE = """\
Picture of a video game, 1280 x 720 pixels, x to the right and y down. The camera is behind the hero, who stands
in the middle at the bottom and is not a candidate. The hero is looking for: {target}{name}.
candidates: everybody and everything of the same kind (for a person: every person) that is even partly in the
picture. Look at the edges and right beside the hero first. what: the looks in about ten words: hair, clothes with colours,
standing or sitting. floor_x, floor_y:
where it touches the floor, for a person between the feet. When the feet are below the picture, estimate where
they would be: then floor_y is more than 720, up to 1000. looks_like_target: 0 to 10, by the looks only.
label: the small white name that floats in the picture over what the hero has selected, else empty.
label_kind: what this name belongs to. A proper name is a person, "Rat" is an animal, "Chest" is a thing.
label_over: the index of the candidate under this name, -1 when it belongs to something else or there is none.
message: text of the game at the top, else empty.
free_way: can the hero walk straight to the best candidate? false when a wall, a door frame or something big is
between them. Then first_x, first_y: the point on the floor to walk to first, for example the middle of a
doorway, a little behind it. Else both 0."""


# --- What the picture shows, without a model. Boxes are for 1280 x 720.
def in_water(f) -> bool:
    """Is there water at both sides of the hero? Measured in pictures of one night. By day it is not tried."""
    return blue_water(f) or pale_water(f)


def pale_water(f) -> bool:
    """Toward morning the water shines pale with the sky, much brighter than all above it. No ground does that at night."""
    h, w = f.shape[:2]
    above = np.median(f[int(0.1 * h):int(0.6 * h)])
    for left, right in ((0.26, 0.41), (0.59, 0.74)):
        blue, green, red = np.median(f[int(0.78 * h):int(0.92 * h), int(left * w):int(right * w)].reshape(-1, 3), 0)
        if green < max(30, 2 * above) or not 0 <= blue - green < 8 or not 0.1 * blue < blue - red < 0.4 * blue:
            return False
    return True


def blue_water(f) -> bool:
    h, w = f.shape[:2]
    for left, right in ((0.26, 0.41), (0.59, 0.74)):
        blue, _, red = np.median(f[int(0.78 * h):int(0.92 * h), int(left * w):int(right * w)].reshape(-1, 3), 0)
        if blue < 22 or blue - red < 0.72 * blue:
            return False
    return True


def brighter(f):
    """At night and below deck, people are hardly visible, also for Claude."""
    level = f[100:680].mean()
    if level > 70:
        return f
    power = max(0.3, np.log(95 / 255) / np.log(max(level, 5) / 255))
    return cv2.LUT(f, (255 * (np.arange(256) / 255) ** power).astype(np.uint8))


def has_bar(f, left: int) -> bool:
    """Is there a bar at the bottom? It has a light frame, above and below."""
    line = f[[691, 709], left + 14:left + 154].reshape(-1, 3).astype(int)
    return bool(np.median(line.min(1)) >= 45 and np.abs(line.max(1) - line.min(1)).mean() <= 40)


def air(f) -> float | None:
    """How much air is left, from 0 to 1. None when the hero is not under water."""
    if not (has_bar(f, 556) and has_bar(f, 16)) or has_choices(f) or window(f) is not None:
        return None
    inside = f[695:705, 560:724].astype(int).mean(0)
    return round(float(((inside[:, 2] > 60) & (inside[:, 2] > 2 * inside[:, 0])).mean()), 2)


def health(f) -> float | None:
    """How full the bar at the bottom left is, from 0 to 1. None when the game does not show it."""
    if not has_bar(f, 16):
        return None
    inside = f[695:705, 20:184].astype(int).mean(0)
    red = (inside[:, 2] > 60) & (inside[:, 2] > 2.5 * inside[:, 1])
    return round(float(red.mean()), 2)


def in_world(f) -> bool:
    """The bar of the own health is there only when the hero can move, and it is empty when he is dead."""
    return bool(health(f))


def page(f) -> bool:
    """A sheet of paper lies over the picture, with a text of the game. It stays until a key closes it."""
    return bool((f[140:580, 420:860].min(2) > 150).mean() > 0.6)


def paused(f) -> bool:
    """The menu of the game is open: a word in gold at the top left, and nothing else is so bright around it."""
    blue, red = f[:44, :110, 0].astype(int), f[:44, :110, 2].astype(int)
    gold = (red > 120) & (red - blue > 35)
    return bool(gold[10:28, 14:92].sum() > 150 and gold.sum() - gold[8:30, 12:96].sum() < 20)


def dead(f) -> bool:
    # On average, because under water some blue shines through the empty bar.
    return health(f) == 0 and bool(f[695:705, 20:184].mean() < 25) and not has_choices(f)


def rest(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        yield


def stays_dead(see, pause=rest):
    """Is he really dead? For a moment the bar looks empty too, when the game takes it away because somebody speaks."""
    for _ in range(4):
        if not dead(see()):
            return False
        yield from pause(0.2)
    return True


def has_choices(f) -> bool:
    """A flat grey box at the bottom, with a brighter line around it."""
    inside = f[690:708, 260:1020].astype(int)
    grey = np.abs(inside.max(2) - inside.min(2)).mean() < 8
    line = f[569:574, 260:1020].astype(int).mean(2).max(0).mean()
    return bool(grey and inside.std() < 9 and 20 < inside.mean() < 60 and line > inside.mean() + 25)


def window(f) -> int | None:
    """How many things lie in the open window of a chest or a body. None when there is no such window."""
    there = things_in(f, LEFT)
    return None if there is None else sum(there)


LOG = (slice(100, 595), slice(330, 950))            # the page of the quest log
LISTS = (slice(170, 580), slice(562, 945))          # the names of the quests at its right
SECTIONS = (166, 225, 283)                          # current, completed, failed


def log_section(f) -> int | None:
    """Which part of the open quest log is chosen. Its name is white, the others are yellow."""
    blue = [int(np.percentile(f[y - 18:y + 18, 430:540, 0], 97)) for y in SECTIONS]
    return int(np.argmax(blue)) if max(blue) > 200 and sorted(blue)[-2] < max(blue) - 25 else None


def log_rows(f) -> list[int]:
    """Where each name of a quest stands, from top to bottom."""
    bright = (f[LISTS].min(2) > 110).sum(1) > 2
    found, start = [], None
    for y, b in enumerate([*bright, False]):
        if b and start is None:
            start = y
        elif not b and start is not None:
            if y - start >= 5:
                found.append(LISTS[0].start + (start + y) // 2)
            start = None
    return found


CHOICE_BOX = (slice(578, 706), slice(248, 1030))


def choice_lines(f) -> list[tuple[int, int]]:
    """From where to where each line of the choices goes, inside CHOICE_BOX."""
    return spans((f[CHOICE_BOX].max(2) > 110).sum(1) > 0)


def rows(f) -> list[float]:
    """How bright each line of the choices is. The selected one is the brightest."""
    letters = f[CHOICE_BOX].max(2).astype(int)
    return [float(np.percentile(line[line > 90], 90)) for line in (letters[a:b] for a, b in choice_lines(f))]


def said(box, reader) -> dict | None:
    """Who says what in a box of speech, read without Claude. None when it is not sure."""
    bright = box.max(2) > 125
    bright[:8] = bright[-8:] = bright[:, :8] = bright[:, -8:] = False      # the frame around it
    places = spans(bright.sum(1) > 0)
    texts = reader.lines(box, places) if places else None
    if not texts:
        return None
    if texts[-1].count('"') % 2:
        texts[-1] = texts[-1].removesuffix('"')        # a corner of the frame
    # A name is white, and what this person says is yellow. The hero speaks in white, without a name.
    white = [np.median(box[a:b][bright[a:b]][:, 0]) > 80 for a, b in places]
    if white[0] and len(texts) > 1 and not any(white[1:]):
        return {"speaker": texts[0], "text": " ".join(texts[1:])}
    return {"speaker": "Hero", "text": " ".join(texts)} if all(white) else None


def spoken(line: dict) -> str:
    """One line for the diary. A remark of the reader about an unreadable picture is not something that a person said."""
    who, text = line["speaker"].strip(" .,:;'\"") or "Somebody", line["text"].strip()
    if (text.startswith("[") or who == "System" or re.search(r"\b(this|the) (image|picture)\b", text)) \
            and re.search(r"\b(legible|visible|readable|unreadable)\b", text, re.I):
        return "Somebody: ... (not understood)"
    return f"{who}: {text}"


def speech(f):
    """The letters in the box at the top, or None when nobody speaks."""
    box = f[18:122, 335:945]
    letters = (box[:, :, 1] > 125) & (box[:, :, 2] > 125)
    return letters if 150 < letters.sum() < 12000 and np.median(box) < 60 else None


def printed(f, reader) -> str:
    """What the game prints on the picture for a moment, like "New entry: ..." for the quest log. Empty when there is nothing."""
    band = f[420:452, 20:900]
    bright = band.max(2) > 110
    if reader is None or not 120 < bright.sum() < 4000 or np.median(band) > 70:
        return ""
    cols = np.where(bright.sum(0) > 0)[0]
    rows = np.where(bright.sum(1) > 0)[0]
    if rows[-1] - rows[0] > 22:                               # one line of letters, not a bright thing of the world
        return ""
    text = reader.lines(band[:, max(cols[0] - 8, 0):cols[-1] + 8], [(int(rows[0]), int(rows[-1]) + 1)])
    return text[0].strip() if text and sum(c.isalpha() for c in text[0]) >= 6 else ""


def speaks(f, reader) -> bool:
    """Does somebody really speak? Bright leaves or rain at the top can look like letters, so the line has to be readable."""
    return speech(f) is not None and (reader is None or said(f[18:122, 335:945], reader) is not None)


class Watcher:
    """Looks, listens, and keeps what it saw until something changes."""

    def __init__(self, screen: Screen, eyes: Eyes, encoders: list):
        self.screen, self.eyes, self.name = screen, eyes, "screen"
        self.encoders, self.given = encoders, []             # how the place is shown, and what they gave at the last look
        self.trail = Trail()
        self.trail.mark(BEGAN)
        self.print, self.print_at = "", 0.0                # what the game printed on the picture last, and when
        self.stale, self.facts, self.new = True, [], []
        self.things: dict[str, dict] = {}
        self.spotted = None                   # (name, to the right, forward): what the game named on the way
        self.boxes, self.letters = [], None
        self.reader = letters()               # None when it is not installed, then Claude reads everything
        self.pool = ThreadPoolExecutor(4)     # Claude reads and looks while the game goes on
        self.journal: dict[str, str] = {}     # of each open quest the newest entry, as the player has read it
        self.keeps_journal = self.keeps_trail = True
        self.bag_facts = lambda: []           # what was in the bag at the last look
        self.can_bring_back = lambda: False   # is there a save to go back to
        self.quests: set[bytes] = set()       # pages of the quest log that were read already
        self.reading: list = []               # what people said, on its way, in the right order
        self.crowd = None                     # a quick eye for people, when it is installed and switched on
        self.looking = None
        self.trace: list | None = None
        self.folder: pathlib.Path | None = None      # where to keep what was seen
        self.looks = 0
        self.player, self.line, self._closed, self._calm = "ai", "", False, None    # who has the controls
        self.answered = lambda line: None     # called when the human has chosen a line in the game
        self.saved = self.bring_back = lambda: None      # keeps a good save, and puts it in the place of the last one
        self.save_before = lambda: False      # puts the save before the last one in its place, when there is one
        self.stood_at = -99.0                 # when the game was saved or loaded the last time: he stood at the save then
        self.health, self.hurt_at = None, -99.0          # what it was the last time, and when he was hurt
        self.bearing = lambda: iter(())       # counts a turn that the game has made
        self.compass, self.turned_by_game, self.step = Compass(CAMERA), False, None      # step: the walk that goes on now
        self.gone = 0.0                       # how far the last walk was
        self.off = 0                          # how far he has turned since the last look

    def feels(self, now: float | None) -> float | None:
        """His health, looked at again. A bar that is not there says nothing."""
        if now and self.health and now < self.health - 0.02:
            self.hurt_at = time.monotonic()
        self.health = now or self.health
        return now

    def doing(self, what: str) -> None:
        """For the page: so that standing still does not look like being stuck."""
        if self.folder is not None:
            (self.folder / "doing.txt").write_text(what)

    def log(self, frame, **what) -> None:
        if self.folder is None:
            return
        if frame is not None:
            self.looks += 1
            what["picture"] = f"look-{self.looks:03}.jpg"
            cv2.imwrite(str(self.folder / what["picture"]), cv2.resize(frame, None, fx=0.75, fy=0.75))
        with open(self.folder / "looks.jsonl", "a") as f:
            f.write(json.dumps({"at": time.time(), **what}, default=str) + "\n")

    # Fast: called again and again while people talk
    def notice(self, f) -> None:
        """What the game prints is news for the player, as a line that somebody says."""
        same = lambda a, b: re.sub(r"\W", "", a).lower() == re.sub(r"\W", "", b).lower()      # "+30" is read as "† 30", too
        if (text := printed(f, self.reader)) and not same(text, self.print):
            self.new.append(Event("dialogue", f"The game shows: {text}", self.name, access=P))
        self.print = text or (self.print if time.monotonic() - self.print_at < 8 else "")
        self.print_at = time.monotonic() if text else self.print_at

    def listen(self, f) -> None:
        self.notice(f)
        now = speech(f)
        if now is not None and self.letters is not None:
            same = (now & self.letters).sum() / max(1, (now | self.letters).sum())
            if same > 0.6:
                return
        self.letters = now
        if now is not None:
            self.boxes.append(f[18:122, 335:945].copy())
            if self.reader or len(self.boxes) >= 2:          # do not wait for the end of the conversation
                self.read_boxes()

    def _read_one(self, box) -> dict:
        one = said(box, self.reader)
        return {"lines": [one]} if one else self._read(box, *self._question(1))

    @staticmethod
    def _question(n: int) -> tuple:
        return (f"{n} text boxes of a game, one below the other. Write each as one line, in this order. The name above "
                "the text is the speaker. Without a name, the speaker is Hero.", LINES)

    # In the background, because without the quick reader it asks Claude
    def read_boxes(self) -> None:
        while self.reader and self.boxes:
            self.reading.append(self.pool.submit(self._read_one, self.boxes.pop(0)))
        while self.boxes:
            some, self.boxes = self.boxes[:8], self.boxes[8:]
            self.reading.append(self.pool.submit(
                self._read, np.vstack(some), *self._question(len(some))))

    def _read(self, *question) -> dict:
        for _ in range(3):
            try:
                return self.eyes.ask(*question)
            except ModelError:
                continue
        # The memory must not look complete when it is not.
        return {"lines": [{"speaker": "Somebody", "text": "... (not understood)"}]}

    def controls(self, who: str) -> None:
        """`who`: "ai", "human", or "answer" when the human only chooses a line in a conversation."""
        self.player, self.line, self._closed, self._calm = who, "", False, None
        self.stale, self.looking = True, None
        self.doing("watches how you play" if who != "ai" else "looks around")

    def _watch(self) -> None:
        """The human plays: hear what is said, and see how the hero is. Nothing of this asks Claude, if the quick reader is there."""
        f = self.screen.frame()
        self.listen(f)
        if (h := health(f)) is not None:
            self.facts = [Fact("hero.health_percent", round(h * 10) * 10, self.name, P, 0.8)]      # not each single point
        if has_choices(f):
            bright, places = rows(f), choice_lines(f)
            line = self.reader and self.reader.lines(f[CHOICE_BOX], [places[int(np.argmax(bright))]]) if bright else None
            if self._closed:                          # the next choice of the same conversation
                self._done()
            elif line:
                self.line = line[0]
            return
        self._closed = True
        self._calm = (self._calm or time.monotonic()) if in_world(f) else None
        if self._calm and time.monotonic() - self._calm > 1.2:
            self._done()

    def _done(self) -> None:
        if self.player == "answer":
            self.answered(self.line or "a line")

    def events(self):
        if self.player != "ai":
            self._watch()
        self.read_boxes()
        if self.player != "ai":
            while self.reading and self.reading[0].done():
                self._heard(self.reading.pop(0).result())
            new, self.new = self.new, []
            return new
        if self.stale and self.looking is None:
            self.looking = self._look()       # at the same time as the reading
            self.read_boxes()                 # what was said while waiting for a calm picture
        while self.reading:
            self._heard(self.reading.pop(0).result())
        new, self.new = self.new, []
        return new

    def _heard(self, answer: dict) -> None:
        for x in answer["lines"]:
            if x["text"].strip() and not x["text"].startswith("("):
                self.new.append(Event("dialogue", line := spoken(x), self.name, access=P))
                who = line.split(":")[0]
                if who not in ("Hero", "Somebody", "Marvin") and not who.startswith("The game") and len(who) < 30:
                    self.trail.mark(f"where he met {who}")

    def read(self):
        if self.stale and self.player == "ai":
            finish, self.looking = self.looking or self._look(), None
            finish()
            self.stale = False
        return self.facts

    def _still(self, f):
        """After a turn or a loaded save the camera still moves, and then every angle is wrong."""
        end, calm = time.monotonic() + 4, 0
        while calm < 5 and time.monotonic() < end:
            time.sleep(0.08)
            new = self.screen.frame()
            moved = np.median(np.abs(new[::8, ::8].astype(int) - f[::8, ::8]))
            calm, f = calm + 1 if moved < 1 else 0, new
        return f

    def _look(self):
        self.doing("looks around")
        end = time.monotonic() + 8          # a loading screen or a word in passing
        while not (health(f := self.screen.frame()) is not None or has_choices(f)) and time.monotonic() < end:
            self.listen(f)
            time.sleep(0.05)
        f = self._still(f)
        for _ in range(3):
            if not page(f):
                break
            self.reading.append(self.pool.submit(self._read, f[110:610, 390:890].copy(), "A page of a game with one text. Write the whole "
                                                 "text as one line, exactly. The speaker is: The game shows a page", LINES))
            self.screen.hold("Escape")
            time.sleep(0.8)
            f = self._still(self.screen.frame())
        self.given = []
        if has_choices(f) or dead(f) or window(f) is not None or not in_world(f):      # a talk, a window, a film: nothing to walk to
            self.given = [e.encode(f) for e in self.encoders if not e.needs_floor]
        if has_choices(f):
            n = len(rows(f))
            job = self.pool.submit(self._read_choices, f, n)
            return lambda: self._know([("dialogue.choices", job.result())])
        if dead(f):
            return lambda: self._know([("hero.dead", True), ("hero.health_percent", 0)])
        if (n := window(f)) is not None:
            return lambda: self._know([("window.things_inside", n)])
        if in_world(f):
            h, w = f.shape[:2]
            hp = [("hero.health_percent", round(100 * health(f)))]
            if in_water(f):
                hp.append(("hero.in_water", True))
            if self.keeps_journal:
                hp += [(f"quest_log.{t}", f"newest entry, as last read: {n}") for t, n in self.journal.items()]
            hp += self.bag_facts()
            if (left := air(f)) is not None:
                hp.append(("hero.air_percent", round(100 * left)))
            if self.crowd:
                self.crowd.begin(f)                        # who is described now may be gone when the mind has decided
            jobs = [self.pool.submit(e.encode, f) for e in self.encoders]
            return lambda: self._know(hp + (self.trail.facts() if self.keeps_trail else []) + self._place([j.result() for j in jobs], h))
        return lambda: self._know([("place.looks_like", "Somebody is speaking, or a film is running.")])

    def shown(self) -> list:
        """What the encoders gave at the last look. Nothing while the human plays: then the mind does not decide."""
        return self.given if self.player == "ai" else []

    def _know(self, facts) -> None:
        self.off = 0
        if not any(k.startswith("thing.") for k, _ in facts):
            self.things = {}
        self.facts = [Fact(k, v, self.name, P, 0.8) for k, v in facts]

    def _read_choices(self, f, n) -> tuple:
        if self.reader and (lines := self.reader.lines(f[CHOICE_BOX], choice_lines(f))):
            return tuple(lines)
        for _ in range(2):
            a = self.eyes.ask(f[565:718, 235:1040], f"The {n} choices in a dialogue of a game, one in each "
                              "line. Write exactly these lines, from top to bottom. Add nothing: many dialogues "
                              "have no line END.", CHOICES)
            if len(a["choices"]) == n:
                break
        # The number of lines in the picture is certain. What is too much was invented.
        return tuple(a["choices"][:n])

    def _place(self, given: list, h: int) -> list:
        """Put together what the encoders gave: the facts for the mind, and the targets for the action blocks."""
        self.given, self.things, facts = given, {}, []
        for o in given:
            self.things |= o.targets
            facts += o.facts
        if self.spotted and not any(self.spotted[0].lower() in name.lower() for name in self.things):
            name, right, forward, *kind = self.spotted    # a model overlooks small plants in the grass, the game does not
            x, y = map(float, CAMERA.picture(right, max(-0.3, forward)))
            thing = {"name": name, "kind": kind[0] if kind else "thing", "floor_x": round(x), "floor_y": min(round(y), h - 1), "sure": True}
            if fact := where(CAMERA, thing):
                self.things = {name: thing} | self.things
                facts.insert(0, (f"thing.{name}", fact))
        self.spotted = None
        return facts


class Run:
    """A block as a generator: each `yield` is one look, `return` gives the Result."""
    needs_ticks = 100_000

    def __init__(self, steps, eye: Watcher, held):
        self.steps, self.eye, self.held = steps, eye, held

    def poll(self):
        try:
            next(self.steps)
        except StopIteration as end:
            self.cancel()
            return end.value

    def cancel(self):
        self.steps.close()
        self.held.release_all()
        self.eye.stale, self.eye.looking = True, None      # a look from before the action is old


class Keys:
    def __init__(self, screen):
        self.screen, self.down = screen, set()

    def set(self, key, on):
        if on != (key in self.down):
            self.screen._key(key, on)
            (self.down.add if on else self.down.discard)(key)

    def press(self, key):
        self.screen.hold(key)

    def release_all(self):
        for key in list(self.down):
            self.set(key, False)


class Attacked(Exception):
    """An animal came in the middle of an action. The fight is over, and `args[0]` is its result."""


def or_death(steps, eye, on_a_way=False, clock=time.monotonic):
    """Any action, and the truth about its end when the hero dies in it: that he died, how much health he had, and who was
    seen when he lost it. An action that ends with something else, like "a new thing came into view", hides his death."""
    last = health(eye.screen.frame())
    if not last:                                   # dead already: only loading is left
        return (yield from steps)
    look_at, job, biter, blows, gone, r = clock() + 0.25, None, "", 0, 0, None
    while gone < 3:
        try:
            next(steps)
        except StopIteration as end:
            r = end.value
            break
        yield
        if job is not None and job.done():
            name, job = job.result(), None
            biter = name if is_beast(name) else biter
        if clock() < look_at:
            continue
        look_at, f = clock() + 0.25, eye.screen.frame()
        now = eye.feels(health(f) if in_world(f) else None)
        gone = gone + 1 if now == 0 and dead(f) else 0
        if now and now < last - 0.02 or gone == 1:
            blows += 1
            if eye.reader and job is None:
                job = eye.pool.submit(name_over, f, eye.reader)
        last = now or last
    f = eye.screen.frame()
    if r is not None and not (dead(f) and (yield from stays_dead(eye.screen.frame))):
        return r
    steps.close()
    if job is not None:
        name = job.result()
        biter = name if is_beast(name) else biter
    if r is not None and "the hero is dead" in r.reason:
        biter = biter if biter and biter not in r.reason else None
        text = r.reason + (f". Near him was: {biter}" if biter else "")
    else:
        before = f" What he did until then: {r.reason}" if r is not None else ""
        text = (f"the hero is dead. His health before the last blow was {last:.0%}, and he was hurt {blows} times in this action. "
                + (f"Near him was: {biter}." if biter else "Who or what hurt him was not seen.") + before)
    eye.trail.died(on_a_way)
    return Result(Status.FAILED, text)


class Block:
    def __init__(self, verb, steps, offers, eye, keys, category=None):
        self.verb, self.name, self.steps, self._offers = verb, f"screen-{verb}", steps, offers
        self.eye, self.keys, self.category = eye, keys, category

    def offers(self, world):
        return [Command(self.verb, a) for a in self._offers(world)]

    def ready(self, command, world):
        return any(fits(c, command) for c in self.offers(world))

    def start(self, command, world):
        def steps():
            if self.eye.turned_by_game:                    # a talk ended without him, for example by the human
                yield from self.eye.bearing()
            try:
                return (yield from or_death(self.steps(**command.args), self.eye, self.verb in ("follow", "search")))
            except Attacked as fight:
                return fight.args[0]
        return Run(steps(), self.eye, self.keys)


def worth_a_stop(passed: dict, name: str, now: float, again: float = 600) -> bool:
    """A name that the game shows beside the way stops the hero once, not each time he comes by. The same name is
    seldom read letter for letter the same, and a few signs without letters are no name."""
    key = "".join(c for c in name.lower() if c.isalpha())
    if len(key) < 4 or key.startswith("marvin") or now - passed.get(key, -again) < again:
        return False
    passed[key] = now
    return True


def written(text: str) -> str:
    """What a model read in the picture. It sometimes writes "none" where nothing stands."""
    text = text.strip("\"' .")
    return "" if text.lower() in ("none", "nothing", "empty", "no name", "no label", "n/a") else text


def is_hero(p) -> bool:
    """He stands in the middle of each picture and is not one of the people."""
    return abs(p.x - CAMERA.width / 2) < 70 and p.y > 680 and p.high > 200


def on_the_walk(then: tuple, right: float, forward: float) -> tuple[float, float]:
    """A place that was seen from a point of a walk, as a place of the whole walk. `then`: where he was, and his heading."""
    x, y, heading = then
    s, c = math.sin(heading), math.cos(heading)
    return x + forward * s + right * c, y + forward * c - right * s


def name_in(target: str) -> str:
    """The name of a person, when the player calls a target by one: "Lea, woman, light top". Else empty."""
    head = target.split(",")[0].strip()
    kinds = {"person", "man", "woman", "figure", "boy", "girl", "people", "somebody", "hero", "animal"}
    return head if re.fullmatch(r"[A-Z][a-z]+", head) and head.lower() not in kinds else ""


def only_name(target: str) -> bool:
    """The player knows the name of somebody, and not what he looks like."""
    return bool(name_in(target)) and "," not in target and len(target.split()) == 1


def lies(target: str) -> bool:
    """Who lies on the ground has to be reached like a thing: the name is low in the picture, and the hero has to stand right there."""
    return bool(re.search(r"\b(dead|lying|corpse|body|bodies|carcass|fallen|remains)\b", target.lower()))


def seen_instead(seen: list) -> str:
    """Who or what was in view while he looked in vain. Each once, the last ones."""
    once = list(dict.fromkeys(w.strip() for w in reversed(seen) if w.strip()))[:5]
    return f". In view meanwhile: {' | '.join(reversed(once))}" if once else ""


def same_name(target: str, label: str) -> bool:
    """The game shows the very name by which the player called somebody."""
    name = name_in(target)
    return bool(name and label) and SequenceMatcher(None, name.lower(), label.lower()).ratio() >= 0.8


def another(target: str, label: str) -> bool:
    """The game shows a name that is not the one the player asked for, so this is somebody else."""
    name = name_in(target)
    return bool(name and label) and SequenceMatcher(None, name.lower(), label.lower()).ratio() < 0.6


def met(target: str, label: str) -> str:
    """Who it was that he spoke with. It says no more than what is known: near him stand others, who look alike."""
    if label.lower() in target.lower():
        return ""
    return f" (he was looking for {target!r}. The one he spoke with has the name {label} above the head: the same one, or somebody beside)"


def quest_news(told: dict, title: str, state: str, notes: list) -> str:
    """What a look into the quest log says: only what is new since the last look comes first. `told` remembers the looks.
    Nothing new: an empty text. The same note is seldom read letter for letter the same, so nearly equal counts as equal.

    @relation(R-SEE-6, scope=function)
    """
    old_state, old = told.get(title, ("", []))
    new = [n for n in notes if not any(SequenceMatcher(None, n, o).ratio() > 0.9 for o in old)]
    told[title] = (state, old + new)
    if not old_state:
        return f"quest log, {title} ({state}): {' '.join(notes)}"
    if not new and state == old_state:
        return ""
    before = f" Older entries: {' '.join(old)}" if old else ""
    return f"quest log, {title} ({state}), new since your last look: {' '.join(new) or 'it is ' + state + ' now'}.{before}"


NAMES = (" When the game shows a name above somebody, begin `name` with this name. scene: one or two sentences, "
         "also with any message or name on the screen. Say only what you see: a person is armed only when a weapon is "
         "clearly in the hand, and a dark shape far away is a figure, not an enemy. A wide flat surface that is pale or blue, with ripples "
         "or bright specks, is water, not snow, sand or open ground: call it water. Marvin is the hero himself, so never list him.")


def adapter(model="claude-haiku-5-5", without=(), encoders=("description",), journal=True, trail=True, bag_in_view=True):
    """`without`: ways of telling that are left out, for comparisons. chosen_words, quest_news.
    `encoders`: the names of the encoders that show the place to the mind, any number of them.
    `journal`: the newest entry of each open quest stays in view, once the player has read it.
    `trail`: the player is told where known places lie, and where the ways led that he took.
    `bag_in_view`: what was in the bag at the last look stays in view."""
    screen, eyes = Screen(), Eyes(model)
    encoders = build(encoders, eyes=eyes, camera=CAMERA, prepare=brighter, more=NAMES)
    if not any(e.names_targets for e in encoders):
        raise ValueError("The action blocks of this game go to a target by its name. So one of the encoders has to name "
                         f"targets: {', '.join(n for n, e in ENCODERS.items() if e.names_targets)}")
    eye, keys = Watcher(screen, eyes, encoders), Keys(screen)
    eye.keeps_journal, eye.keeps_trail = journal, trail
    if "tracks" not in without:
        eye.crowd = crowd(screen.frame, brighter, lambda p: not is_hero(p))

    def pause(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            yield

    def nudge(steps):
        screen.nudge(steps)
        eye.compass.counted(steps)

    def bearing():
        """The game may have turned him, to who speaks to him or in a fight. Compare the picture with the one from before."""
        if not in_world(screen.frame()) or has_choices(screen.frame()):
            return                                         # the talk goes on
        eye.turned_by_game = False
        if dead(screen.frame()):
            return
        found = eye.compass.missing(brighter((yield from still())))
        eye.log(None, turned_by_game=found and [round(found[0]), found[1]])
        if found and found[0]:
            he_turned(found[0])

    def he_turned(steps):
        if eye.step:                                       # in a walk: the walk tells it, with the way until here
            eye.step.turned(steps)
            return
        for k, place in places.items():
            places[k] = CAMERA.after_turn(*place, steps)
        eye.trail.turned(CAMERA, steps)

    def remember():
        """How the world looks before the game may turn him."""
        if not eye.turned_by_game and in_world(f := screen.frame()) and not has_choices(f):
            eye.compass.keep(brighter(f))

    def world_choices():
        return next((f.value for f in eye.facts if f.key == "dialogue.choices"), ())

    def conversation():
        """Listen until there is a choice, or the hero can move again."""
        eye.doing("listens")
        eye.turned_by_game = True                          # to the one who speaks
        since, quiet, gone = None, time.monotonic(), 0
        while True:
            f = screen.frame()
            eye.listen(f)
            if speech(f) is not None:
                quiet = time.monotonic()
            gone = gone + 1 if dead(f) else 0
            if gone > 40 or time.monotonic() - quiet > 60:      # never wait for ever
                return Result(Status.FAILED, "the hero is dead" if gone else "nobody has spoken for a minute, and the hero cannot move")
            if not (has_choices(f) or in_world(f)):
                since = None
            elif since is None:
                since = time.monotonic()
            # Between two parts of a conversation the hero seems to be free for a moment.
            elif time.monotonic() - since > (0.15 if has_choices(f) else 1.2):
                if has_choices(f):
                    return Result(Status.DONE, "now there is a choice")
                yield from bearing()
                return Result(Status.DONE, "the conversation is over")
            yield

    places: dict[str, tuple] = {}            # where a target was last seen, from where the hero is now
    looks: dict[str, str] = {}               # how a target looks from near, better than the first words
    near = [0.35]                            # how near is near enough: people can be spoken to from farther away
    fresh: list[bool] = []                   # the target was seen in the last look, and nobody moved since
    calm: set[str] = set()                   # animals that did nothing when he stood before them
    read_at = [0.0]                          # when the name over somebody was read the last time
    turned: list[bool] = []                  # the last step was only a turn
    names: dict[str, str] = {}               # what the game calls a thing that Claude described
    held: dict[str, bool] = {}               # who was in sight the whole way, so that he cannot be mistaken
    seen: list[str] = []                     # everybody and everything that came into view in this action, in words
    not_him: list[str] = []                  # the looks of those whose name turned out to be another
    went_to = [""]                           # the looks of the one he walks to
    helper = ThreadPoolExecutor(1)

    def find(target):
        if fresh:                            # Claude has just looked at this very place
            fresh.clear()
            t = eye.things[target]
            x, y = t["floor_x"], t["floor_y"]
            if eye.crowd and is_living(target) and (p := eye.crowd.now(x, y)):      # he walked on while the player thought
                eye.log(None, tracked=target, was=(x, y), now=(round(p.x), round(p.y)))
                x, y = round(p.x), round(p.y)
                places[target] = tuple(map(float, CAMERA.floor(x, y)))
            if math.hypot(*places[target]) > near[0] + 0.4:
                return Spot(True, x, y)
        if held.pop(target, False) and (spot := (yield from at_once(target))):
            return spot
        eye.doing("looks where to go")
        frame = yield from still()
        if eye.crowd and is_living(target):
            eye.crowd.begin(frame)
        name = names.get(target)
        job = helper.submit(eye.eyes.ask, brighter(frame), WHERE.format(
            target=target, name=(f", its name is {name}" if name else "")
            + (f". Seen from nearer: {looks[target]}" if target in looks else "")
            + (UNKNOWN + (f" and 0 for these, who have another name: {' | '.join(not_him)}" if not_him else "") if only_name(target) and target not in looks else "")), FIND)
        yield from watchful(job)             # "stop" works while Claude looks
        a = job.result()
        label, a["message"] = written(a["label"]), written(a["message"])
        if a["message"]:
            eye.new.append(Event("message", a["message"], "screen", access=P))
        seen.extend(c["what"] for c in a["candidates"])
        found = [c for c in a["candidates"] if c["floor_y"] > CAMERA.horizon + 12]
        if eye.crowd and is_living(target):                # who walks is not any more where Claude saw him
            for c in found:
                if p := eye.crowd.now(c["floor_x"], c["floor_y"]):
                    c["floor_x"], c["floor_y"] = round(p.x), round(p.y)
            eye.crowd.end()
        spots = [tuple(map(float, CAMERA.floor(c["floor_x"], c["floor_y"]))) for c in found]
        rated = [(s, 10 if name and label == name and a["candidates"].index(c) == a["label_over"]
                      else c["looks_like_target"]) for s, c in zip(spots, found)]
        best = pick(rated, places.get(target))
        expected = places.get(target)
        spot = Spot(False, label=label, message=a["message"])
        if best is not None:
            c = found[best]
            went_to[0] = c["what"]
            if sure(rated, best, expected):
                looks[target] = c["what"][:120]
            # The way that Claude names leads to the one that looks best, and this may be another one.
            way = (not a["free_way"] and a["first_y"] and rated[best][1] == max(x for _, x in rated)
                   and math.hypot(*spots[best]) > near[0])
            spot = Spot(True, c["floor_x"], c["floor_y"], (a["first_x"], a["first_y"]) if way else None,
                        label, False, a["message"])
        kind = eye.things[target]["kind"]
        fits = a["label_kind"] == kind or not {a["label_kind"], kind} & {"person", "animal"}
        # Claude listed this name as somebody else when it looked around
        over = best is not None and a["candidates"].index(found[best]) == a["label_over"]
        other = label and any(k.startswith(label) for k in eye.things if k != target) and not target.startswith(label) \
            and not (over and rated[best][1] >= 8)         # unless now, from near, the name is clearly over the one who is meant
        # The game shows the name of what the key would take. For a thing this is enough, when it has the right name.
        named = (a["label_kind"] == kind == "thing" and label and target.lower().startswith(label.lower())
                 and not any(k.lower().startswith(label.lower()) for k in eye.things if k != target))
        # He was called by his name, and the game shows this name: it is he, whatever he looks like in the dark.
        called = a["label_kind"] == kind == "person" and same_name(target, label)
        if called or label and fits and not other and (label == name if name else named or selected(
                expected, spots[best] if best is not None else None, rated[best][1] if best is not None else 0,
                over)):
            spot = replace(spot, visible=True, on_target=True)      # the place stays the calculated one
        elif best is not None:
            spot.away = is_living(target) and expected is not None and math.hypot(*expected) < near[0] + 0.3 < math.hypot(*spots[best]) - 0.5
            places[target] = spots[best]
        if eye.trace is not None:            # for finding mistakes: what was seen, and where
            f = frame.copy()
            cv2.circle(f, (spot.x, spot.y), 12, (0, 255, 0), 3)
            eye.trace.append((spot, f))
        eye.log(frame, target=target, spot=vars(spot), answer=a, expected=expected, now=places.get(target))
        if label and a["label_kind"] == "person" and another(target, label):
            spot.on_target = False                         # the right looks, but the game shows another name
            if over and only_name(target):
                not_him.append(went_to[0])
                places.pop(target, None)
        if spot.on_target:
            names[target] = spot.label
        return spot

    def named_ahead(f) -> tuple:
        """The name that the game shows before him, and the place of the person under it. None when it is no person."""
        name = "" if foe(f) or speech(f) is not None else name_over(f, eye.reader, GROUND)
        if not name_in(name) or not eye.crowd:
            return name, None
        ahead = [(abs(p.x - CAMERA.width / 2), *map(float, CAMERA.floor(p.x, p.y))) for p in eye.crowd.find(f) if p.y > CAMERA.horizon + 30]
        _, *place = min((a for a in ahead if a[0] < 130), default=(0, None))
        return name, place if place != [None] else None

    def is_living(target) -> bool:
        return eye.things[target]["kind"] in ("person", "animal")

    def at_once(target):
        """He went after somebody and never lost sight of him, so the one before him is the one who was meant. No need to ask
        Claude: until it has answered, he would be gone again. None when this is not certain."""
        f = screen.frame()
        label = name_over(f, eye.reader) if eye.reader else ""
        if label and not another(target, label) and names.get(target, label) == label and is_beast(label) == (eye.things[target]["kind"] == "animal"):
            listed = any(k.startswith(label) for k in eye.things if k != target) and not target.startswith(label)
            if not listed:
                names[target] = label
                eye.log(f, target=target, at_once=label)
                x, y = CAMERA.picture(*places.get(target, (0.0, near[0])))
                return Spot(True, round(float(x)), round(float(y)), label=label, on_target=True)
        if label and another(target, label) and only_name(target):
            not_him.append(went_to[0])                     # now he knows one who is not meant
            places.pop(target, None)
            return None
        if target not in places:
            return None
        people = eye.crowd.find(f)
        yield
        right, forward = places[target]
        ahead = [p for p in people if math.dist(CAMERA.floor(p.x, p.y), (right, forward)) < 1.0 + 0.3 * math.hypot(right, forward)]
        if len(ahead) != 1 or math.hypot(*CAMERA.floor(ahead[0].x, ahead[0].y)) < near[0] + 0.4:
            return None                                    # nobody, or several, or he stands right here: then Claude has to look
        p = ahead[0]
        places[target] = tuple(map(float, CAMERA.floor(p.x, p.y)))
        eye.log(f, target=target, goes_on=(round(p.x), round(p.y)))
        return Spot(True, round(p.x), round(p.y), away=True)

    def start(target):
        t = eye.things[target]
        places.clear()
        looks.clear()
        calm.clear()
        seen.clear()
        not_him.clear()
        names.clear()                            # to know somebody again later is for the player, not for a block
        fresh[:] = [] if eye.off else [True]
        turned.clear()
        held.clear()
        places[target] = CAMERA.after_turn(*map(float, CAMERA.floor(t["floor_x"], t["floor_y"])), eye.off)

    def angle(t):
        """How far to turn to face it. He may have turned already since the last look."""
        return (CAMERA.aim(t["floor_x"], t["floor_y"]) or (0, 0))[0] - eye.off

    def still():
        f, calm, end = screen.frame(), 0, time.monotonic() + 2
        while calm < 4 and time.monotonic() < end:
            yield from pause(0.06)
            new = screen.frame()
            calm = calm + 1 if np.median(np.abs(new[::8, ::8].astype(int) - f[::8, ::8])) < 1 else 0
            f = new
        return f

    def killed(before):
        """Of what he died. Without the cause he learns the wrong thing from it."""
        name = name_over(screen.frame(), eye.reader) if eye.reader else ""
        name = name if is_beast(name) else eye.print if is_beast(eye.print) else ""
        return "the hero is dead, " + (f"killed by an animal: {name}" if name else "something killed him, it was not seen what") + f". Before that he had {before:.0%} health"

    def fell():
        return (yield from stays_dead(screen.frame))

    def guarded(step, wades=False):
        eye.step = step
        try:
            return (yield from looked_after(step, wades))
        finally:
            eye.step = None

    def looked_after(step, wades):
        """Polls a walk, and looks after water, bites and animals. `wades`: he is on his way out of the water. Returns its result, or None after each look."""
        before, looks_at_bar, wet, deaf = health(screen.frame()), 0, 0, 0.0
        swims = wades or in_water(screen.frame())
        while (r := step.poll()) is None:
            looks_at_bar += 1
            wet = wet + 1 if not swims and looks_at_bar % 4 == 0 and in_water(screen.frame()) else 0 if looks_at_bar % 4 == 0 else wet
            if wet >= 3:
                keys.release_all()
                eye.gone = math.hypot(*step.at)
                eye.log(None, aim=step.aim, result="water")
                return Result(Status.INTERRUPTED, "he came into water and stopped. When he goes on from here, he swims")
            if looks_at_bar % 8 == 0 and before and (now := health(screen.frame())) is not None and now < before - 0.02:
                if not now and not (yield from fell()):    # somebody speaks to him, and the game fades the bar out
                    continue
                keys.release_all()
                eye.gone = math.hypot(*step.at)
                if not now or not eye.reader:
                    return Result(Status.INTERRUPTED if now else Status.FAILED,
                                  f"something hurt the hero: health {before:.0%} -> {now:.0%}" if now else killed(before))
                r = yield from defend()                    # a bite takes a second, and a thought takes ten
                return Result(Status.FAILED if r.status is Status.FAILED and dead(screen.frame()) else Status.INTERRUPTED,
                              f"something attacked the hero (health {before:.0%} -> {now:.0%}) and he defended himself: {r.reason}")
            if looks_at_bar % 8 == 4:
                yield from ready()
            if looks_at_bar % 16 == 10:
                remember()
                eye.notice(f := screen.frame())
                if page(f):
                    keys.release_all()
                    eye.gone = math.hypot(*step.at)
                    return Result(Status.INTERRUPTED, "the game shows a page with a text. It is in `recent`")
            if looks_at_bar % 4 == 2 and time.monotonic() > deaf and speech(f := screen.frame()) is not None:
                if not speaks(f, eye.reader):
                    deaf = time.monotonic() + 0.7          # look again soon, but do not read each picture
                    yield
                    continue
                keys.release_all()                         # somebody speaks: who walks on does not hear the end of it
                eye.gone = math.hypot(*step.at)
                end = time.monotonic() + 12
                while time.monotonic() < end and speech(f) is not None and in_world(f):
                    eye.listen(f)
                    yield from pause(0.15)
                    f = screen.frame()
                if not in_world(f):                        # they speak to him, and he may have to answer
                    r = yield from conversation()
                    return Result(Status.INTERRUPTED, f"somebody spoke to the hero, {r.reason}")
                return Result(Status.INTERRUPTED, "somebody spoke near him, and he stopped to listen. What was said is in `recent`")
            yield
        return r

    def walk(x, y, passing):
        # The shortest press of the key moves the hero by about 0.4, so near the target he only turns.
        # When that was not enough the last time, he goes one step.
        distance = (CAMERA.aim(x, y) or (0, 9))[1]
        close = distance < max(0.8, near[0] + 0.2) and not turned and not passing      # a doorway has to be walked through
        turned.clear()
        if close:
            turned.append(True)
        eye.doing("walks")
        step = Walk(screen.frame, lambda on: keys.set("w", on), nudge, CAMERA, x, y,
                    reach=9 if close else near[0] if passing is False and distance > near[0] + 0.4 else
                    0.35 if distance > 0.8 else distance - 0.05,
                    sidestep=lambda d: (keys.set("a", d < 0), keys.set("d", d > 0)))
        who = next((k for k, place in places.items() if is_living(k) and math.dist(place, CAMERA.floor(x, y)) < 0.05), None)
        if eye.crowd and who and not passing and not close:
            step = After(step, eye.crowd, screen.frame, (x, y), near[0])
        try:
            r = yield from guarded(step)
        finally:                                           # also when he is stopped or dies on the way
            eye.trail.walked(step.now, math.hypot(*step.at))
        if r.reason.startswith(("he came into water", "something attacked", "the hero is dead", "something hurt", "somebody spoke", "the game shows a page")):
            return r
        eye.gone = math.hypot(*step.at)
        eye.log(None, walk=(x, y), aim=step.aim, passing=passing, turn_only=close, result=r.reason)
        for k, place in places.items():
            places[k] = step.now(*place)
        if r.reason.startswith(After.THERE):
            places[who], held[who] = step.now(*step.goes_to), True
            return r
        yield from pause(0.4)
        if not in_world(screen.frame()):         # somebody spoke to the hero on the way
            r = yield from conversation()
            return r if r.status is Status.FAILED else Result(Status.INTERRUPTED, f"somebody spoke to the hero, {r.reason}")
        return r

    def search(target):
        """Turn to where it was last seen. When it is not there, look around."""
        right, forward = places.pop(target, (1.0, 0.3))
        yield from spin(math.atan2(right, forward) / (2 * math.pi) * CAMERA.circle)

    def go_to(target):
        start(target)
        near[0] = 0.35
        r = yield from approach(lambda: find(target), walk, search=lambda: search(target), tries=6)
        return Result(r.status, r.reason + seen_instead(seen)) if r.status is Status.FAILED and "out of view" in r.reason else r

    def go_with(target):
        """Stay with a person who walks: go to him again and again, until he stands still. One decision of the mind."""
        start(target)
        near[0], far, stood = 1.2, [0.0], 0

        def walked(x, y, passing):
            r = yield from walk(x, y, passing)
            far[0] += eye.gone
            return r
        steps = lambda: f"{round(far[0] * 3)} steps with him"
        end = time.monotonic() + WITH
        while time.monotonic() < end:
            eye.doing("goes with somebody")
            before = far[0]
            r = yield from approach(lambda: find(target), walked, search=lambda: search(target), tries=5)
            if r.status is Status.INTERRUPTED:
                return r
            if r.status is not Status.DONE:
                return Result(Status.DONE if far[0] > 3 else Status.FAILED, f"{steps()}, then he was lost from view: {r.reason}")
            stood = stood + 1 if far[0] - before < 1.0 else 0
            if stood >= 2:
                return Result(Status.DONE, f"{steps()}, and now he stands still. The hero is beside him")
            yield from pause(1.5)
        return Result(Status.DONE, f"{steps()}, and he still walks on")

    hunt = {"for": "", "saw": []}                          # what he looks for on his way, and what he saw there
    labels, passed = ThreadPoolExecutor(1), {}             # names that he has seen on his way, and when

    def onward(f, target, known, swims):
        text = ONWARD.format(target=target, known=known, point=SWIMS if swims else ON_LAND)
        if hunt["for"]:
            return helper.submit(eye.eyes.ask, brighter(f), text + LOOKS_FOR.format(look_for=hunt["for"]), NEXT_SEARCH)
        return helper.submit(eye.eyes.ask, brighter(f), text, NEXT)

    def follow(target):
        return (yield from travel(target))

    def search_for(look_for, along):
        """Look for something along a way, for a long time, past all that it is not. Where to look is for the player to decide."""
        return (yield from travel(along, look_for))

    def travel(target, look_for=""):
        """Take a way, and remember where it led and what was there."""
        hunt.update({"for": look_for, "saw": []})
        eye.trail.sets_out(target)
        r = Result(Status.INTERRUPTED, Trail.STOPPED)
        try:
            r = yield from go_along(target)
            if look_for:
                seen = f". On the way he saw: {', '.join(hunt['saw'])}" if hunt["saw"] else ""
                r = Result(r.status, r.reason + ("" if "FOUND" in r.reason else f". Not found: {look_for}") + seen)
        finally:
            eye.trail.arrived(re.sub(r"^\d+ steps along it,? ?(then:? )?", "", r.reason).split(". On the way he saw")[0], hunt["saw"][-5:])
            hunt.update({"for": "", "saw": []})
        return r

    def go_along(target):
        """Go on and on along a way. One decision of the mind. He looks ahead while he walks, so that he seldom has to stop."""
        start(target)
        first, known, far, dips = eye.things[target], ", ".join(k for k in eye.things if k != target) or "nothing", 0.0, 0
        near[0] = 0.35
        yield from spin(angle(first))
        limit, turns_left = (FAR_SEARCH, 2) if hunt["for"] else (FAR, 0)
        for leg in range(3 * LEGS if hunt["for"] else LEGS):
            eye.doing(f"looks for {hunt['for']}"[:60] if hunt["for"] else "follows the way")
            for _ in range(4):                             # who swims looks around until he sees land
                f = yield from still()
                swims = in_water(f)
                job = onward(f, target, known, swims)
                yield from watchful(job)
                a = job.result()
                if a["goes_on"] or not swims:
                    break
                yield from spin(CAMERA.circle / 4)
            eye.log(f, follow=target, answer=a, far=round(far, 1), swims=swims)
            steps = f"{round(far * 3)} steps along it"
            if (fresh := news(a)) and (leg or hunt["for"]) and not swims:
                if at := new_at(a):
                    eye.spotted = (fresh, *at)
                return Result(Status.DONE, came(steps, fresh))
            if not a["goes_on"] and turns_left and not swims:   # who searches does not give up at the first bend
                turns_left -= 1
                yield from spin(CAMERA.circle / 4 * (1 if turns_left else -2))
                continue
            if not a["goes_on"]:
                return Result(Status.DONE if far > 1 else Status.FAILED, f"{steps}, it does not go on from here")
            r, seen = yield from stride(target, known, a, swims, far)
            far += eye.gone
            steps = f"{round(far * 3)} steps along it"
            if seen:
                return Result(Status.DONE, came(steps, seen))
            if "into water" in r.reason and dips < 2:       # one wet foot: back to the land he came from, never on across a lake
                dips += 1
                yield from back_to_land()
                if hunt["for"] and turns_left and not in_water(screen.frame()):
                    turns_left -= 1                        # he faces where he came from: look to one side of it, then to the other
                    yield from spin(CAMERA.circle / 4 * (1 if turns_left else -2))
                    continue
                dry = "He went back to the land" if not in_water(screen.frame()) else "He still stands in it"
                return Result(Status.DONE if far > 1 else Status.FAILED, f"{steps}, then water ends the way. {dry}")
            if r.status is not Status.DONE:
                return Result(r.status if r.status is Status.INTERRUPTED or far < 1 else Status.DONE, f"{steps}, then: {r.reason}")
            if not in_world(screen.frame()):
                r = yield from conversation()
                return Result(Status.INTERRUPTED, f"somebody spoke to the hero, {r.reason}")
            if far > limit:
                break
        return Result(Status.DONE, f"{round(far * 3)} steps along it, and it still goes on")

    def back_to_land():
        """Turn around and walk the last steps back, until he stands on dry ground."""
        eye.doing("goes back to the land")
        yield from spin(CAMERA.circle / 2)
        for _ in range(3):
            x, y = CAMERA.picture(0.0, 2.5)
            step = Walk(screen.frame, lambda on: keys.set("w", on), nudge, CAMERA, float(x), float(y),
                        sidestep=lambda d: (keys.set("a", d < 0), keys.set("d", d > 0)))
            try:
                r = yield from guarded(step, wades=True)
            finally:
                step.cancel()
            eye.gone = math.hypot(*step.at)
            eye.trail.walked(step.now, eye.gone)
            eye.log(None, back_to_land=round(eye.gone, 1), result=r.reason)
            if r.status is Status.INTERRUPTED or not in_water(screen.frame()):
                return

    def new_at(a):
        """Where the new thing is, as (to the right, forward), so that he can go to it. None when it is too far away to say."""
        if a["new_y"] < CAMERA.horizon + 12:
            return None
        return tuple(map(float, CAMERA.floor(a["new_x"], a["new_y"])))

    def came(steps, what):
        return f"{steps}, then he FOUND it: {what}. {'It is among the things in view now' if eye.spotted else 'It is still far away'}" if hunt["for"] else f"{steps}, then something new came into view: {what}"

    def news(a):
        """For what he stops. Who looks for something keeps the rest in mind and walks on."""
        if not hunt["for"]:
            return a["new"] if is_new(a) else ""
        if a["found"]:
            return a["new"] or hunt["for"]
        if is_new(a) and not any(SequenceMatcher(None, a["new"].lower(), s.lower()).ratio() > 0.6 for s in hunt["saw"]):
            hunt["saw"] = [*hunt["saw"], a["new"]][-10:]
        return ""

    def is_new(a):
        return bool(written(a["new"]))

    def stride(target, known, a, swims, far):
        """Walk without stopping: the next look is asked for on the way, and its answer bends the way. Returns the result and what is new."""
        # A point at the horizon says only in which direction.
        low = lambda a: (a["x"], max(a["y"], CAMERA.horizon + 25))
        eye.doing("walks along the way")
        step = Walk(screen.frame, lambda on: keys.set("w", on), nudge, CAMERA, *low(a), endless=True,
                    sidestep=lambda d: (keys.set("a", d < 0), keys.set("d", d > 0)))
        run, job, mark, seen, stop, looks, label = guarded(step), None, None, "", False, 0, None
        try:
            while True:
                try:
                    next(run)
                except StopIteration as end:
                    r = end.value
                    break
                if job is None and not stop and (mark := step.mark()) and not in_water(f := screen.frame()):
                    job, looks = onward(f, target, known, False), looks + 1
                    asked = *step.at, step.heading         # where he was and looked when this picture was taken
                if job is not None and job.done():
                    a = job.result()
                    eye.log(f, follow=target, answer=a, far=round(far + math.hypot(*step.at), 1), swims=False, walking=True)
                    job, seen = None, news(a)
                    if seen:
                        r = Result(Status.DONE)
                        if at := new_at(a):
                            eye.spotted = (seen, *step.now(*on_the_walk(asked, *at)))
                        break
                    if a["goes_on"]:
                        step.steer(*low(a), mark)          # a point that is behind him already changes nothing
                    stop = not a["goes_on"] or looks >= (40 if hunt["for"] else 12) or far + math.hypot(*step.at) > (FAR_SEARCH if hunt["for"] else FAR)
                    if not a["goes_on"]:
                        r = Result(Status.DONE)            # stop here, and look calmly before he believes it
                        break
                if eye.reader and label is None:           # the game shows the name of what is right in front of him
                    label = labels.submit(named_ahead, screen.frame())
                    from_here = *step.at, step.heading
                    there = step.at[0] + 0.6 * math.sin(step.heading), step.at[1] + 0.6 * math.cos(step.heading)
                elif label is not None and label.done():
                    (name, who), label = label.result(), None
                    if hunt["for"] and name and name.lower() not in hunt["for"].lower():
                        if worth_a_stop(passed, name, time.monotonic()):
                            hunt["saw"] = [*hunt["saw"], name][-10:]
                    elif worth_a_stop(passed, name, time.monotonic()):
                        r, seen = Result(Status.DONE), f"{name}, close to him"
                        eye.spotted = (name, *step.now(*on_the_walk(from_here, *who)), "person") if who else (name, *step.now(*there))
                        break
                if step.waits and (stop or job is None):   # the way ends here, or it needs a calm look
                    r = Result(Status.DONE)
                    break
                yield
        finally:                                           # also when he is stopped or dies on the way
            step.cancel()
            eye.gone = math.hypot(*step.at)
            eye.trail.walked(step.now, eye.gone)
        eye.log(None, stride=looks, gone=round(eye.gone, 1), result=r.reason)
        if job is not None:
            yield from watchful(job)                       # its answer is for a place that he has left
        return r, seen

    def defend(comes=0.0, turns=12, begun=lambda: None):
        """Strike back at once at whatever animal is there. Also for the guard, while the player thinks."""
        eye.doing("fights")
        if not turns and (sign := alarm()) and sign[1] in eye.things:                # he only stands ready: with his face to the animal
            way = round(angle(eye.things[sign[1]]))
            yield from spin(way, 0.1)
            eye.off += way
        remember()
        eye.turned_by_game = True                          # to the animal
        r = yield from brawl(screen.frame, keys, health, lambda f: name_over(f, eye.reader), lambda: spin(CAMERA.circle / 6, 0.12), comes=comes, turns=turns, begun=begun)
        yield from bearing()
        return r

    def ready(before=None):
        """An animal is right here, or has bitten already: fight, and end the action. `before`: the health a moment ago."""
        f = screen.frame()
        now = health(f)
        hurt = before is not None and now is not None and now < before - 0.02
        if not eye.reader or now is None or not (hurt or foe(f) and (sign := alarm()) and sign[1] not in calm):
            return
        if not now and not (yield from fell()):
            return
        keys.release_all()
        if now:
            began = []
            r = yield from (defend() if hurt else defend(8.0, 0, lambda: began.append(1)))
            if not hurt and not began:
                calm.add(sign[1])                          # it does nothing, so it does not stop him again
                return
            now = health(screen.frame())
            raise Attacked(Result(Status.INTERRUPTED if now else Status.FAILED, f"an animal came, and he fought: {r.reason}"))
        raise Attacked(Result(Status.FAILED, "something killed the hero"))

    def watchful(job):
        """Waits for an answer of Claude, and does not let himself be bitten meanwhile."""
        before = health(screen.frame())
        while not job.done():
            yield from ready(before)
            yield from pause(0.08)

    def fight(target):
        """Walk up to an animal and fight it until one of them is down."""
        start(target)
        near[0] = 2.2                                      # the animal comes the rest of the way
        t = eye.things[target]
        if (CAMERA.aim(t["floor_x"], t["floor_y"]) or (0, 9))[1] > 2.8:
            r = yield from approach(lambda: find(target), walk, search=lambda: search(target), tries=3)
            if r.status is not Status.DONE:                # it has attacked first, or it is gone
                return r
        else:
            yield from spin(angle(t), 0.1)
        return (yield from defend(comes=8.0))

    def interact(target):
        start(target)
        person = eye.things[target]["kind"] in ("person", "animal")
        low = lies(target)
        near[0] = 0.9 if person and not low else 0.35

        def feel():
            """At the place of a thing: does the game show a name when he turns a little? Many things are only decoration."""
            for way in (0, -30, 60, 30, -120) if eye.reader else ():
                if way:
                    yield from spin(way / 360 * CAMERA.circle, 0.25)
                f = screen.frame()
                name, who = (name_over(f, eye.reader, GROUND), None) if low else named_ahead(f)
                if name and who is None:                   # a person beside it is not the thing
                    return Spot(True, on_target=True, label=name)
            return None

        def step_up(x, y, passing):
            """After the walk to a thing he feels for it at once, instead of looking again."""
            if person and not low and not passing and (CAMERA.aim(x, y) or (0, 9))[1] < 0.35:
                # Right at his feet a small mistake turns him anywhere, and his own back hides the other one.
                keys.set("s", True)
                yield from pause(0.6)
                keys.set("s", False)
                back = lambda r, f: (r, f + BACK)
                eye.trail.walked(back, BACK)
                for k, place in places.items():
                    places[k] = back(*place)
                eye.log(None, stepped_back=BACK)
                yield from pause(0.3)
                return Result(Status.DONE, "a step back, look again")
            r = yield from walk(x, y, passing)
            if person and not low or passing or r.status is not Status.DONE or "look again" in r.reason:
                return r
            if (spot := (yield from feel())) is not None:
                done = yield from act(spot)
                return Result(Status.INTERRUPTED, "\0" + done.reason) if done else r
            return r

        def act(spot):
            remember()
            r = yield from use(spot)
            if person and r is None:                       # he turned to somebody who did not answer
                yield from bearing()
            return r

        def use(spot):
            keys.set("Control_L", True)
            yield from pause(0.12)
            keys.set("w", True)
            yield from pause(0.3)
            keys.release_all()
            end = time.monotonic() + 1.5
            while time.monotonic() < end:
                if not in_world(screen.frame()):
                    r = yield from conversation()
                    who = met(target, spot.label)
                    eye.trail.mark(f"where he met {spot.label}")
                    return Result(r.status, f"with {spot.label}{who}, {r.reason}")
                yield
            if window(screen.frame()) is not None:
                yield from pause(0.6)                      # it fades in
                n = window(screen.frame()) or 0
                return Result(Status.DONE, f"{spot.label} is open, {n} things inside")
            if person and not low:
                return None
            if eye.reader and SequenceMatcher(None, name_over(screen.frame(), eye.reader, GROUND).lower(), spot.label.lower()).ratio() > 0.7:
                return Result(Status.DONE, f"used {spot.label}. It is still there, so he did not take it. No window opened and nobody spoke")
            eye.bag.taken.append(spot.label)
            return Result(Status.DONE, f"took {spot.label}, it is not there any more. What he took is in the bag")
        if not person and math.hypot(*places[target]) < 0.6:   # he stands at it, and has read its name here: he need not look for it
            yield from spin(angle(eye.things[target]), 0.25)
            fresh.clear()
            if (spot := (yield from feel())) is not None and SequenceMatcher(None, target.split(",")[0].lower(), spot.label.lower()).ratio() > 0.8 and (done := (yield from act(spot))):
                return done
        r = yield from approach(lambda: find(target), step_up, act, lambda: search(target), patience=3 if person and not low else 2)
        if r.status is Status.FAILED and "out of view" in r.reason:
            return Result(r.status, r.reason + seen_instead(seen))
        return Result(Status.DONE, r.reason[1:]) if r.reason.startswith("\0") else r

    def choose(say):
        """The answer is named by its words. A number is easy to get wrong: the player meant one line and named another."""
        known = world_choices()
        close = difflib.get_close_matches(say, known, 1, 0.6)
        if not close:
            return Result(Status.FAILED, f"nobody can say {say!r} here. The answers are: " + " | ".join(known))
        index = known.index(close[0])
        lines = rows(screen.frame())
        if len(lines) != len(world_choices()):
            return Result(Status.FAILED, f"cannot match the choices with the {len(lines)} lines in the picture")
        for _ in range(12):
            lines = rows(screen.frame())
            now = int(np.argmax(lines))
            if now == index:
                break
            keys.press("Down" if now < index else "Up")
            yield from pause(0.2)
        else:
            return Result(Status.FAILED, "could not select this line")
        words = world_choices()[index]
        keys.press("Return")
        yield from pause(0.6)
        r = yield from conversation()
        return r if "chosen_words" in without else Result(r.status, f"you chose to say: \"{words}\". Then: {r.reason}")

    def spin(steps, rest=0.6):
        left = round(steps)
        if eye.crowd and left:
            eye.crowd.end()
        while left:
            step = max(-PORTION, min(PORTION, left))
            nudge(step)
            left -= step
            yield from pause(RHYTHM)
        yield from pause(rest)
        he_turned(round(steps))

    def turn(direction):
        yield from spin({"left": -1, "right": 1, "around": 2}[direction] * CAMERA.circle / 4)
        return Result(Status.DONE)

    # The first key that has the wanted effect is kept, so nobody has to know the keys of this window.
    take = ["Control_L", "Return", ("Control_L", "Left"), ("Control_L", "Right"), ("Control_L", "Up"), ("Control_L", "w"), "space"]
    leave = ["Escape", "Tab", "BackSpace", "s"]

    def first_that_works(tried, worked):
        for key in list(tried):
            if isinstance(key, tuple):
                screen.both(*key, 0.15)
            else:
                keys.press(key)
            yield from pause(0.5)
            if worked():
                tried.remove(key)
                tried.insert(0, key)
                eye.log(None, key=key, works=True)
                return True
        return False

    def take_all():
        n = start_n = window(screen.frame()) or 0
        for side in ("", "Left", "Left"):                 # the selected place can be on the side of the hero
            if side:
                keys.press(side)
                yield from pause(0.3)
            while n and (yield from first_that_works(take, lambda: (window(screen.frame()) or 0) < n)):
                n = window(screen.frame()) or 0
            if not n:
                break
        yield from first_that_works(leave, lambda: window(screen.frame()) is None)
        return Result(Status.DONE if n < start_n else Status.FAILED, f"took {start_n - n} of {start_n} things")

    def close_window():
        done = yield from first_that_works(leave, lambda: window(screen.frame()) is None)
        return Result(Status.DONE if done else Status.FAILED, "" if done else "the window is still open")

    told = {}                                              # what the quest log said at the last look

    def read_quests():
        """Open the quest log like a human, look at each page, and read them after it is closed."""
        def go(key, seconds=0.35):
            keys.press(key)
            yield from pause(seconds)
        pages, lists, is_open = [], [], True
        yield from go("l", 0.9)
        try:
            for _ in range(8):
                if log_section(screen.frame()) in (0, None):
                    break
                yield from go("Up")
            if log_section(screen.frame()) != 0:
                return Result(Status.FAILED, "the quest log did not open")
            f = screen.frame()
            for i, y in enumerate(log_rows(f)):
                yield from go("Right")
                for _ in range(i):
                    yield from go("Down", 0.15)
                yield from go("Return", 0.6)
                pages.append(np.vstack([f[y - 14:y + 14, 562:945], np.zeros((8, 383, 3), np.uint8)]))
                pages[-1] = np.vstack([np.pad(pages[-1], ((0, 0), (0, 620 - 383), (0, 0))), screen.frame()[LOG]])
                yield from go("Escape")
                yield from go("Left")
            for state in ("done", "failed"):
                yield from go("Down")
                f = screen.frame()
                if n := len(log_rows(f)):
                    lists.append((state, n, f[LISTS]))
            yield from go("Escape", 0.5)
            is_open = False
        finally:
            if is_open:
                keys.press("Escape")
        asked = [(p, eye.pool.submit(eye.eyes.ask, p, "A quest of a game: its title in the first line, below it the "
                                     "notes about it, parted by ---. Write them exactly.", QUEST)) for p in pages if p.tobytes() not in eye.quests]
        listed = [(s, n, eye.pool.submit(eye.eyes.ask, f, f"{n} titles of quests, one in each line. Write exactly these "
                                         "lines, from top to bottom.", CHOICES)) for s, n, f in lists]
        while not all(j.done() for *_, j in asked + listed):
            yield
        new = []
        for p, job in asked:
            a = job.result()
            eye.quests.add(p.tobytes())
            notes = [n for n in a["notes"] if n.strip(" -")]
            new.append((a["title"].strip(), "open", notes))
        for state, n, job in listed:
            new += [(t.strip(), state, []) for t in job.result()["choices"][:n]]
        changed = []
        for title, state, notes in new:
            eye.journal.pop(title, None)
            if state == "open" and notes:
                eye.journal[title] = notes[-1]
            text = quest_news(told if "quest_news" not in without else {}, title, state, notes)
            if text:
                changed.append(title)
                eye.new.append(Event("quest", text, eye.name, {"quest": title, "state": state, "text": notes[-1] if notes else ""}, P))
        news = "" if "quest_news" in without else f". New since your last look: {', '.join(changed)}" if changed else ". Nothing new since your last look"
        return Result(Status.DONE, f"{len(pages)} open quests, {sum(n for _, n, _ in lists)} closed{news}")

    def swim_up():
        end = time.monotonic() + 12
        keys.set("Alt_L", True)
        while air(screen.frame()) is not None:
            if time.monotonic() > end:
                return Result(Status.FAILED, "still under water, something is above the hero")
            yield
        yield from pause(0.5)
        return Result(Status.DONE, "the hero is at the surface and can breathe")

    def go_back():
        eye.bring_back()
        return (yield from load_game(chosen=True))

    def load_game(chosen=False):
        trap = not chosen and time.monotonic() - eye.stood_at < TRAP and eye.save_before()
        if paused(screen.frame()):                         # behind the menu the key does nothing
            screen.hold("Escape")
            yield from pause(1)
        keys.press("F9")
        yield from pause(3)
        end = time.monotonic() + 30
        while not in_world(screen.frame()):
            if time.monotonic() > end:
                return Result(Status.FAILED, "the game did not load")
            yield
        yield from pause(1)
        eye.bag.old = True
        eye.turned_by_game, eye.compass.then = False, None
        if not eye.trail.loaded():                         # he stands at the save again, and knows what he found since
            eye.trail = Trail()
            eye.trail.mark(BEGAN)
        eye.stood_at = time.monotonic()
        return Result(Status.DONE, "the hero lives again and stands where the game was saved. " + (
            "He had died right after the last save, so this is the save before it. " if trap else "") + "What he did after that did not happen in the world, but you remember it")

    def things(world):
        return [{"target": k.removeprefix("thing.")} for k in world.facts if k.startswith("thing.")]

    def places_to_go(world):
        """Not what is right beside the hero: going there is no step forward. A way is to be followed."""
        return [a for a in things(world) if (t := world.get(f"thing.{a['target']}"))["kind"] != "way" and t["steps_away"] > 2]

    def people(world):
        return [a for a in things(world) if world.get(f"thing.{a['target']}")["kind"] == "person"]

    def ways_on(world):
        return [a for a in things(world) if world.get(f"thing.{a['target']}")["kind"] == "way"]

    def places_to_search(world):
        return [{"look_for": "<what you look for, in your own words>", "along": a["target"]} for a in ways_on(world)]

    def alarm():
        """A living animal that is near: the game shows its name, or the last look has found it. The player is still thinking about it."""
        if eye.reader and foe(f := screen.frame()) and time.monotonic() - read_at[0] > 0.7:
            read_at[0] = time.monotonic()
            if is_beast(name := name_over(f, eye.reader)):
                return eye.looks, name
        for name, t in list(eye.things.items()):
            if (t["kind"] == "animal" or is_beast(name)) and not re.search(r"dead|corpse|carcass|lying|body|remains", name.lower()) \
                    and (CAMERA.aim(t["floor_x"], t["floor_y"]) or (0, 99))[1] < 4.5:
                return eye.looks, name
        return None

    def animals(world):
        """Only animals, never people. Who is hurt badly may still try it, that is for the player to decide."""
        return [a for a in things(world) if eye.reader and (world.get(f"thing.{a['target']}")["kind"] == "animal" or is_beast(a["target"]))]

    def living(world):
        return [a for a in things(world) if eye.things.get(a["target"], {}).get("kind") != "way"]

    def answers(world):
        return [{"say": c} for c in dict.fromkeys(world.get("dialogue.choices", ()))]

    def opened(world):
        return [{}] if world.get("window.things_inside") is not None else []

    def full(world):
        return opened(world) if world.get("window.things_inside") else []

    def ways(world):
        return [] if world.get("dialogue.choices") or world.get("hero.dead") or opened(world) else [{"direction": d} for d in ("left", "right", "around")]

    def can_read(world):
        return [{}] if world.get("hero.health_percent") and not world.get("dialogue.choices") else []

    def can_load(world):
        return [{}] if world.get("hero.dead") else []

    def can_go_back(world):
        return [{}] if eye.can_bring_back() and not world.get("dialogue.choices") and not opened(world) else []

    def in_bag(world):
        return [{"item": i} for i in bag.things] if can_read(world) else []

    def under_water(world):
        return [{}] if world.get("hero.air_percent") is not None and not world.get("hero.dead") else []
    eye.defend, eye.alarm, eye.bearing = defend, alarm, bearing
    bag = Bag(screen.frame, keys, pause, health, lambda f: eye.reader.find(f)[0])
    if bag_in_view:
        eye.bag_facts = bag.facts
    eye.bag = bag
    make = lambda *a, **k: Block(*a, eye, keys, **k)
    hunts = [] if "search" in without else [make("search", search_for, places_to_search)]
    return [eye], keys, hunts + [make("follow", follow, ways_on), make("go_to", go_to, places_to_go), make("go_with", go_with, people), make("interact", interact, living), make("fight", fight, animals),
                         make("choose", choose, answers, category="relationship"), make("turn", turn, ways),
                         make("load_game", load_game, can_load),
                         make("go_back", go_back, can_go_back),
                         make("swim_up", swim_up, under_water),
                         make("read_quests", read_quests, can_read),
                         make("look_in_bag", bag.look, lambda w: can_read(w) if eye.reader else []), make("use", bag.use, in_bag),
                         make("take_all", take_all, full), make("close_window", close_window, opened)]
