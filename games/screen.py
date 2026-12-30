"""Eyes and hands for a game on an invisible gamescope screen. Not made for one game.

    uv run --no-project --with python-xlib python games/screen.py shot FILE.png
    ... key Return | hold w 1.5 | both Control_L w | click 640 360 | turn 300 0 | windows
Several commands can follow each other, separated by a comma argument: key Up , wait 0.5 , key Return
"""
import functools
import os
import re
import subprocess
import sys
import threading
import time

from Xlib import X, XK, display
from Xlib.ext import xtest

from hands import Own


def find_game() -> tuple[str, str]:
    """The X and the Wayland display inside the gamescope that a start script began with BACKSEAT=1. Never the desktop, never another game."""
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            env = open(f"/proc/{pid}/environ", "rb").read()
        except OSError:
            continue
        if b"GAMESCOPE_LIMITER_FILE=" in env and b"BACKSEAT=1" in env and (m := re.search(rb"(?:^|\0)DISPLAY=(:\d+)", env)):
            if m[1] not in (b":0", os.environ.get("DISPLAY", "").encode()):
                w = re.search(rb"(?:^|\0)GAMESCOPE_WAYLAND_DISPLAY=([^\0]+)", env)
                return m[1].decode(), w[1].decode() if w else "gamescope-0"
    raise SystemExit("no game is running")


def alone(do):
    """The connection to the game hangs when two threads use it at the same time."""
    @functools.wraps(do)
    def inner(self, *a, **k):
        with self.lock:
            return do(self, *a, **k)
    return inner


class Screen:
    def __init__(self):
        self.lock = threading.RLock()
        self.name, self.wayland = find_game()
        self.d, self.own = display.Display(self.name), Own()

    @alone
    def _key(self, name, down):
        code = self.d.keysym_to_keycode(XK.string_to_keysym(name))
        if not code:
            raise SystemExit(f"unknown key: {name}")
        self.own.press(code, down)
        xtest.fake_input(self.d, X.KeyPress if down else X.KeyRelease, code)
        self.d.sync()

    def hold(self, name, seconds=0.08):
        self._key(name, True)
        try:
            time.sleep(float(seconds))
        finally:
            self._key(name, False)

    key = hold

    def both(self, first, second, seconds=0.3):
        """Hold the first key and press the second one."""
        self._key(first, True)
        try:
            time.sleep(0.12)
            self.hold(second, seconds)
            time.sleep(0.12)
        finally:
            self._key(first, False)

    def click(self, x, y, button=1):
        xtest.fake_input(self.d, X.MotionNotify, x=int(x), y=int(y))
        for kind in (X.ButtonPress, X.ButtonRelease):
            self.own.press(("button", int(button)), kind == X.ButtonPress)
            xtest.fake_input(self.d, kind, int(button))
            self.d.sync()
            time.sleep(0.08)

    def turn(self, dx, dy=0):
        """Move the mouse relative to where it is, in small steps."""
        dx, dy = int(dx), int(dy)
        n = max(1, max(abs(dx), abs(dy)) // 10)
        for i in range(n):
            xtest.fake_input(self.d, X.MotionNotify, detail=1,
                             x=dx * (i + 1) // n - dx * i // n, y=dy * (i + 1) // n - dy * i // n)
            self.d.sync()
            time.sleep(0.008)

    @alone
    def nudge(self, dx, dy=0):
        """Move the mouse in one step, without waiting."""
        xtest.fake_input(self.d, X.MotionNotify, detail=1, x=int(dx), y=int(dy))
        self.d.sync()

    def wait(self, seconds):
        time.sleep(float(seconds))

    def game_window(self):
        """The largest visible window, which is the game."""
        def area(w):
            g = w.get_geometry()
            return g.width * g.height * (w.get_attributes().map_state == X.IsViewable and bool(w.get_wm_name()))
        return max(self.d.screen().root.query_tree().children, key=area)

    @alone
    def frame(self):
        """The picture now, as a numpy array (height, width, blue-green-red). Takes about 2 ms."""
        import numpy as np
        if getattr(self, "window", None) is None:
            self.window = self.game_window()
            self.size = self.window.get_geometry()
        w, h = self.size.width, self.size.height
        data = self.window.get_image(0, 0, w, h, X.ZPixmap, 0xffffffff).data
        return np.frombuffer(data, np.uint8).reshape(h, w, 4)[:, :, :3].copy()

    def save(self, path):
        """Like shot, but quicker."""
        import cv2
        cv2.imwrite(path, self.frame())
        print(path)

    def shot(self, path):
        path = os.path.abspath(path)
        if os.path.exists(path):
            os.remove(path)
        subprocess.run(["gamescopectl", "screenshot", path], capture_output=True, timeout=10,
                       env={**os.environ, "GAMESCOPE_WAYLAND_DISPLAY": self.wayland})
        for _ in range(50):
            if os.path.exists(path) and os.path.getsize(path):
                time.sleep(0.15)
                return print(path)
            time.sleep(0.1)
        raise SystemExit("no picture")

    def windows(self):
        for w in self.d.screen().root.query_tree().children:
            g, a = w.get_geometry(), w.get_attributes()
            print(hex(w.id), w.get_wm_name(), g.width, g.height, g.x, g.y,
                  "visible" if a.map_state == X.IsViewable else "hidden")


if __name__ == "__main__":
    s, command = Screen(), []
    for word in [*sys.argv[1:], ","]:
        if word != ",":
            command.append(word)
        elif command:
            if command[0] not in ("shot", "save", "key", "hold", "both", "click", "turn", "wait", "windows"):
                raise SystemExit(f"unknown command: {command[0]}")
            getattr(s, command[0])(*command[1:])
            command = []
