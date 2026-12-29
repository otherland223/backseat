# Requirements: R-STEER-1, R-STEER-2, R-STEER-11, R-ASK-10
"""Notices when the human uses keyboard or mouse in the window of the game.

gamescope shows the keys of the AI and of the human as the same keyboard. But the program knows
what it has pressed itself, so everything else comes from the human.
"""
import collections
import select
import struct
import threading
import time

GIVE_BACK = "F10"           # gives the controls back, or takes them
ANSWER = {"Up", "Down", "Return", "KP_Enter", *"123456789"}      # in a conversation they only choose a line
# These belong to the desktop, for example to change the window or the volume
IGNORE = ("Alt", "Super", "Meta", "Hyper", "ISO_", "XF86", "Print", "Num_Lock", "Caps_Lock", "Scroll_Lock")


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
    """Turns key presses of the human into: take over, only answer, or give back."""

    def __init__(self, session, choice_is_open):
        self.session, self.choice_is_open, self.alt = session, choice_is_open, False

    def pressed(self, name: str) -> None:
        s = self.session
        if name == GIVE_BACK:
            s.hand_back() if s.body.owner == "human" else s.take_over()
        elif name.startswith(IGNORE):
            return
        elif s.body.owner == "ai":
            s.take_over(answering=name in ANSWER and self.choice_is_open())
        elif s.answering and name not in ANSWER:
            s.take_over()                       # more than an answer


def listen(name_of_display: str, own: Own, pressed, end: threading.Event, ready=lambda: None) -> None:
    """Calls `pressed(name)` for each key and click of the human, until `end` is set."""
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
                pressed(f"button {code}" if e.evtype == xinput.RawButtonPress
                        else names.get(d.keycode_to_keysym(code, 0), "") or f"key {code}")
    d.close()
