"""Connects a running player with the page, through two files in the folder of the run.

`player.json` says what the player asks and how it is set. The page appends what the human wants
to `inbox.jsonl`. So the page can be another program, and nothing of it touches the game.

@relation(R-TELL-6, R-TELL-10, R-ASK-4, R-STEER-4, scope=file)
"""
from __future__ import annotations

import json
import os
import pathlib
import threading
import time

FRESH = 10          # seconds. An older player.json was left behind by a program that broke off


def state(folder: pathlib.Path) -> dict | None:
    """What the player in this folder says about itself, or None when no player runs there."""
    f = folder / "player.json"
    try:
        if time.time() - f.stat().st_mtime > FRESH:
            return None
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return None


def problem(message) -> str:
    """Why a message from the page is not accepted, or an empty string."""
    if not isinstance(message, dict) or not message or set(message) - {"text", "question", "hold", "preset", "wait", "wait_big"}:
        return "unknown message"
    if not isinstance(message.get("text", ""), str) or len(message.get("text", "")) > 1000:
        return "the text is too long"
    if not all(type(message.get(k, 0)) is int for k in ("question", "hold")):
        return "not a number"
    return ""


def tell(folder: pathlib.Path, message: dict) -> None:
    with open(folder / "inbox.jsonl", "a") as f:
        f.write(json.dumps(message) + "\n")


class Link:
    """In the program of the player: shows its state, and passes on what the page says."""

    def __init__(self, folder: pathlib.Path, human, session, every: float = 0.25):
        self.folder, self.human, self.session, self.every = folder, human, session, every
        self.inbox = folder / "inbox.jsonl"
        self.read = self.inbox.stat().st_size if self.inbox.exists() else 0      # a run that goes on: not the old words
        self._last, self._written = None, 0.0
        human.page = True
        self.step()
        self._end = threading.Event()
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()

    def _work(self) -> None:
        while not self._end.wait(self.every):
            try:
                self.step()
            except (OSError, ValueError) as e:      # a full disk must not end the thread
                self.human.show(f"    The page is not reached: {e}")

    def step(self) -> None:
        self._listen()
        now, left, q, g = time.time(), self.human.left(), self.human.question, self.session.gate
        new = {"preset": g.preset, "wait": g.wait, "wait_big": g.wait_big, "paused": self.session.paused,
               "owner": self.session.body.owner,
               "question": q and {"number": q["number"], "why": q["why"], "options": q["options"], "replies": q["replies"],
                                  "own": q["own"], "until": None if left is None else round(now + left)}}
        if new != self._last or now - self._written > FRESH / 4:
            part = self.folder / "player.part"
            part.write_text(json.dumps(new))
            os.replace(part, self.folder / "player.json")
            self._last, self._written = new, now

    def _listen(self) -> None:
        if not self.inbox.exists():
            return
        with open(self.inbox, "rb") as f:
            f.seek(self.read)
            data = f.read()
        data = data[:data.rfind(b"\n") + 1]          # the last line may be half written
        self.read += len(data)
        for line in data.splitlines():
            try:
                message = json.loads(line)
                if not problem(message):
                    self._hear(message)
            except (ValueError, TypeError):         # one bad message must not lose the next one
                continue

    def _hear(self, m: dict) -> None:
        if "hold" in m:
            self.human.hold(m["hold"])
        if {"preset", "wait", "wait_big"} & set(m):
            self.session.set_asking(**{k: m[k] for k in ("preset", "wait", "wait_big") if k in m})
        if "question" in m:
            self.human.answer(m["question"], m.get("text", "").strip())
        elif m.get("text", "").strip():
            self.human.hear(m["text"].strip())

    def close(self) -> None:
        self._end.set()
        self._thread.join(5)
        self.human.page = False
        (self.folder / "player.json").unlink(missing_ok=True)
