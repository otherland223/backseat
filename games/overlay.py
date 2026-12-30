"""Shows questions and short notes on top of the picture of the game, in the same window.

gamescope has a layer above the game for this, see layer.py. The picture that the AI looks at comes from the window of the game alone, so it never sees these boxes.

@relation(R-TELL-12, R-ASK-4, R-ASK-9, scope=file)
"""
import functools
import os
import pathlib
import subprocess
import textwrap
import threading
import time

from layer import Layer

INK, SOFT, GOLD, BACK = (232, 229, 222, 255), (170, 168, 160, 255), (227, 179, 95, 255), (18, 21, 27, 222)
PICTURE = pathlib.Path("/tmp/gamescope.png")      # gamescope always writes it there
NOTE = 7                                          # seconds that a note stays


@functools.lru_cache(maxsize=32)
def font(size: int, bold: bool = False):
    from PIL import ImageFont
    try:
        name = subprocess.run(["fc-match", "-f", "%{file}", "sans:bold" if bold else "sans"], capture_output=True, text=True, timeout=5).stdout
        return ImageFont.truetype(name, size)
    except (OSError, subprocess.SubprocessError):
        return ImageFont.load_default(size)


def box(lines, width: int, k: float, frame=False):
    """A box with lines of (text, colour, size, bold), broken to the width. `k` is the scale: 1 for a height of 720."""
    from PIL import Image, ImageDraw
    pad, rows = round(16 * k), []
    for text, colour, size, bold in lines:
        f = font(round(size * k), bold)
        letters = max(8, int((width - 2 * pad) / (f.getlength("abcdefghij nopqrstu") / 19)))
        for part in textwrap.wrap(text, letters) or [""]:
            rows.append((part, colour, f, round(size * k * 1.36)))
        rows[-1] = (*rows[-1][:3], rows[-1][3] + round(5 * k))      # a little air between the lines
    w = min(width, 2 * pad + max(round(r[2].getlength(r[0])) for r in rows))
    im = Image.new("RGBA", (w, 2 * pad + sum(r[3] for r in rows)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), round(9 * k), fill=BACK, outline=GOLD if frame else None, width=max(1, round(1.5 * k)))
    y = pad
    for part, colour, f, high in rows:
        d.text((pad, y), part, font=f, fill=colour)
        y += high
    return im


def draw(view: dict, width: int, height: int) -> list:
    """What is on the picture now, as a list of (x, y, image). Without anything to say the picture is empty."""
    k, out = height / 720, []
    gap, q = round(24 * k), view.get("question")
    if q:
        left = "" if q["left"] is None else f"   {q['left']} s"
        own = q["own"]
        if view.get("talk"):                      # the game itself shows the lines
            lines = [("Your decision" + left, INK, 19, True), ("Choose the line in the game: arrow keys and Enter", SOFT, 15, False)]
            if own is not None:
                lines.append((f"The AI would say: {q['options'][own]}" if own >= 0 else "The AI is still thinking", GOLD, 15, False))
        else:
            lines = [("Your decision" + left, INK, 19, True)] + ([(q["why"], SOFT, 15, False)] if q["why"] else [])
            lines += [(f"{i + 1}   {o}" + ("   (the AI would do this)" if i == own else ""), GOLD if i == own else INK, 17, False)
                      for i, o in enumerate(q["options"])]
            lines.append(("Press the number, or F2 for your own words", SOFT, 14, False))
        im = box(lines, round(430 * k), k, frame=True)
        out.append((width - im.width - gap, gap, im))
    elif view.get("note"):
        im = box([(view["note"], INK, 15, False)], round(620 * k), k)
        out.append((width - im.width - gap, gap, im))
    if view.get("text") is not None:
        im = box([("Tell the AI", INK, 17, True), (view["text"][-300:] + "|", GOLD, 19, False),
                  ("Enter sends it, Escape closes this", SOFT, 14, False)], round(760 * k), k, frame=True)
        out.append(((width - im.width) // 2, height - im.height - round(90 * k), im))
    elif view.get("thought") and not (q and view.get("talk")):
        im = box([(view["thought"], INK, 16, False)], round(860 * k), k)
        out.append(((width - im.width) // 2, height - im.height - round(40 * k), im))
    return out


class Overlay:
    """The thread that keeps the boxes on the picture up to date, and reserves the keys that belong to them."""

    def __init__(self, name_of_display: str, wayland: str, hands, every: float = 0.05):
        self.name, self.wayland, self.hands, self.every = name_of_display, wayland, hands, every
        self.thought, self.note, self.note_until = "", "", 0.0
        self.size, self.layer, self._measured, self._keys = (1280, 720), None, 0.0, frozenset()
        self._question, self._talk, self._owner = None, False, None
        self.problem = ""
        self._end = threading.Event()
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()

    def say(self, text: str) -> None:
        self.note, self.note_until = text, time.monotonic() + NOTE

    def close(self) -> None:
        self._end.set()
        self._thread.join(3)

    def view(self) -> dict:
        h, s = self.hands, self.hands.session
        q, owner = s.human.question, ("answer" if s.answering else s.body.owner)
        if q is None:
            self._question, self._talk = None, False
        elif q["number"] != self._question:
            self._question, self._talk = q["number"], h.choice_is_open()
        if owner != self._owner:
            if owner == "human":
                self.say("You play. F10 gives the controls back")
            elif self._owner == "human":
                self.say("The AI plays again")
            elif self._owner is None:
                self.say("The AI plays. Press any key to play yourself, F2 to tell it something, F3 to see its thoughts")
            self._owner = owner
        left = s.human.left()
        note = "It stopped. F2: tell it something, or go on" if s.paused else self.note if time.monotonic() < self.note_until else ""
        return {"question": q and {"why": q["why"], "options": q["options"], "own": q["own"], "left": None if left is None else round(left)},
                "talk": self._talk, "text": h.text, "note": note, "thought": self.thought if h.thoughts and owner == "ai" else ""}

    def _work(self) -> None:
        from Xlib import display, error
        try:
            self.d = display.Display(self.name)
            self.root, last = self.d.screen().root, None
            while not self._end.wait(self.every):
                view = self.view()
                self._reserve(view)
                if view == last:
                    continue
                opens = view["question"] or view["text"] is not None
                if self._measured == 0 or opens and time.monotonic() - self._measured > 20:
                    self._measure()
                if self._show(draw(view, *self.size)):
                    last = view
            self.d.close()
            if self.layer:
                self.layer.close()
        except (error.XError, error.ConnectionClosedError, OSError) as e:
            self.problem = str(e)                 # mostly the game was closed. The keys and the page still work

    def _reserve(self, view: dict) -> None:
        """These keys do not reach the game: all while you write, and the numbers while they answer a question."""
        from Xlib import XK, X
        keys = frozenset(self.hands.reserved(view["question"] and not view["talk"]))
        if keys == self._keys:
            return
        code = lambda k: self.d.keysym_to_keycode(XK.string_to_keysym(k))      # noqa: E731
        for k in self._keys - keys:
            self.d.ungrab_keyboard(X.CurrentTime) if k == "all" else self.root.ungrab_key(code(k), X.AnyModifier)
        for k in keys - self._keys:
            if k == "all":
                self.root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime)
            else:
                self.root.grab_key(code(k), X.AnyModifier, False, X.GrabModeAsync, X.GrabModeAsync)
        self.d.sync()
        while self.d.pending_events():
            self.d.next_event()                   # the listener hears them too
        self._keys = keys

    def _measure(self) -> None:
        """The size of the window on the desktop. gamescope tells it nobody, but a picture of its screen has it."""
        from PIL import Image
        from Xlib import Xatom
        self._measured = time.monotonic()
        if PICTURE.exists():                      # somebody else's picture
            return
        self.root.change_property(self.d.intern_atom("GAMESCOPECTRL_DEBUG_REQUEST_SCREENSHOT"), Xatom.CARDINAL, 32, [4])
        self.d.sync()
        for _ in range(40):
            time.sleep(0.05)
            try:
                with Image.open(PICTURE) as im:
                    im.load()                     # fails while it is half written
                    size = im.size
            except (OSError, SyntaxError):
                continue
            os.remove(PICTURE)
            if size != self.size and self.layer:
                self.layer.close()
                self.layer = None
            self.size = size
            return

    def _show(self, boxes: list) -> bool:
        import numpy as np
        from PIL import Image
        if self.layer is None:
            if not boxes:
                return True
            self.layer = Layer(self.wayland, self.size)
        w, h = self.size
        whole = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        for x, y, im in boxes:
            whole.paste(im, (x, y))
        p = np.asarray(whole).astype(np.uint16)
        return self.layer.show(np.concatenate([p[..., 2::-1] * p[..., 3:] // 255, p[..., 3:]], 2).astype(np.uint8).tobytes())
