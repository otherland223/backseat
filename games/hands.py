"""Notices when the human uses keyboard or mouse in the window of the game.

gamescope shows the keys of the AI and of the human as the same keyboard. But the program knows
what it has pressed itself, so everything else comes from the human.

@relation(R-STEER-1, R-STEER-2, R-STEER-11, R-ASK-10, scope=file)
"""
import collections
import select
import struct
import threading
import time

GIVE_BACK = "F10"           # gives the controls back, or takes them
ANSWER = {"Up", "Down", "Return", "KP_Enter", *"123456789"}      # in a conversation they only choose a line
TELL, THOUGHTS = "F2", "F3"  # write to the AI, and see what it thinks
# These belong to the desktop, for example to change the window or the volume. Control and Shift alone are often
# a part of such a combination, for example to leave a program for game streaming
IGNORE = ("Alt", "Control", "Shift", "Super", "Meta", "Hyper", "ISO_", "XF86", "Print", "Num_Lock", "Caps_Lock", "Scroll_Lock")


class Own:
    """What the AI has pressed. Filled by the one who presses, asked by the one who listens."""

    def __init__(self, clock=time.monotonic):
        self.clock, self.events, self.down, self.lock = clock, collections.deque(), set(), threading.Lock()

    def press(self, what, down: bool) -> None:
        with self.lock:
            self.events.append((what, down, self.clock()))
            (self.down.add if down else self.down.discard)(what)

    def is_mine(self, what) -> bool:
        """Was this key press made by the AI? Each press counts once, and a held key repeats itself."""
        with self.lock:
            while self.events and self.clock() - self.events[0][2] > 2:
                self.events.popleft()
            for e in self.events:
                if e[0] == what and e[1]:
                    self.events.remove(e)
                    return True
            return what in self.down


class Hands:
    """Turns key presses of the human into: take over, only answer, give back, or words for the AI."""

    def __init__(self, session, choice_is_open):
        self.session, self.choice_is_open = session, choice_is_open
        self.text, self.thoughts = None, False          # what the human is writing now. None: nothing

    def reserved(self, numbers_answer: bool) -> set[str]:
        """The keys that must not reach the game now."""
        if self.text is not None:
            return {"all"}
        return {GIVE_BACK, TELL, THOUGHTS} | (set("123456789") if numbers_answer else set())

    def _write(self, name: str, letter: str) -> None:
        if name in ("Return", "KP_Enter", "Escape"):
            text, self.text = self.text.strip(), None
            self.session.write(False)
            if text and name != "Escape":
                self.session.human.hear(text)
        elif name == "BackSpace":
            self.text = self.text[:-1]
        elif letter and letter.isprintable() and len(self.text) < 1000:
            self.text += letter

    def pressed(self, name: str, letter: str = "") -> None:
        s = self.session
        q = getattr(s.human, "question", None)
        if self.text is not None:
            self._write(name, letter)
        elif name == TELL:
            self.text = ""
            s.write(True)
        elif name == THOUGHTS:
            self.thoughts = not self.thoughts
        elif q and s.body.owner == "ai" and name.isdigit() and 0 < int(name) <= len(q["replies"]) and not self.choice_is_open():
            s.human.answer(q["number"], q["replies"][int(name) - 1])
        elif name == GIVE_BACK:
            s.hand_back() if s.body.owner == "human" else s.take_over()
        elif name.startswith(IGNORE):
            return
        elif s.body.owner == "ai":
            s.take_over(answering=name in ANSWER and self.choice_is_open())
        elif s.answering and name not in ANSWER:
            s.take_over()                       # more than an answer


def letter(d, code: int, state: int) -> str:
    """The character of a key, with Shift, Caps Lock and AltGr."""
    sign = d.keycode_to_keysym(code, (state & 1) + (4 if state & 0x80 else 0))
    c = chr(sign) if 32 <= sign < 256 else chr(sign - 0x1000000) if 0x1000000 < sign < 0x1110000 else "€" if sign == 0x20AC else ""
    return c.swapcase() if state & 2 and c.isalpha() else c


def listen(name_of_display: str, own: Own, pressed, end: threading.Event, ready=lambda: None) -> None:
    """Calls `pressed(name, letter)` for each key and click of the human, until `end` is set."""
    from Xlib import XK, display
    from Xlib.ext import xinput
    d = display.Display(name_of_display)
    d.screen().root.xinput_select_events([(xinput.AllMasterDevices, xinput.RawKeyPressMask | xinput.RawButtonPressMask)])
    d.sync()
    names = {v: k[3:] for k, v in vars(XK).items() if k.startswith("XK_")}
    ready()
    while not end.is_set():
        if not d.pending_events():
            select.select([d.fileno()], [], [], 0.1)
        while d.pending_events():
            e = d.next_event()
            if e.type != d.extension_event.GenericEvent or e.evtype not in (xinput.RawKeyPress, xinput.RawButtonPress):
                continue
            code = struct.unpack_from("<HII", e.data)[2]
            what = ("button", code) if e.evtype == xinput.RawButtonPress else code
            if not own.is_mine(what):
                if e.evtype == xinput.RawButtonPress:
                    pressed(f"button {code}")
                else:
                    state = d.screen().root.query_pointer().mask
                    pressed(names.get(d.keycode_to_keysym(code, 0), "") or f"key {code}", letter(d, code, state))
    d.close()
