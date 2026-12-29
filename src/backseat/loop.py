"""Plays a number of decisions. Waits while the human has stopped it, and survives a bad answer of the model."""
from __future__ import annotations

import time
from typing import Callable

from .claude_cli import ModelError
from .session import Session

TRIES = 3


def play(session: Session, decisions: int, after: Callable[[int], bool | None] = lambda n: None,
         show: Callable[[str], None] = print, rest: float = 0.2) -> None:
    """`after` is called after each decision with its number. It can return True to end."""
    wrong = 0
    while session.decisions < decisions:
        before = session.decisions
        try:
            session.turn()
        except ModelError as e:
            wrong += 1
            show(f"    ERROR {e}")
            if wrong >= TRIES:
                raise
        else:
            wrong = 0
        if session.decisions > before:
            if after(session.decisions):
                return
        elif getattr(session.human, "gone", False):
            return                      # it waits for an answer, and nobody is there to give one
        else:
            time.sleep(rest)            # stopped, or it waits for the human
