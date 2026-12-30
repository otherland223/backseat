"""Plays a number of decisions. Waits while the human has stopped it, and survives a bad answer of the model.

@relation(R-QUA-2, scope=file)
"""
from __future__ import annotations

import time
from typing import Callable

from .ports import ModelError
from .session import Session

TRIES = 3


def play(session: Session, decisions: int, after: Callable[[int], bool | None] = lambda n: None,
         show: Callable[[str], None] = print, rest: float = 0.2,
         spent: Callable[[], float] = lambda: 0.0, limit: float | None = None) -> None:
    """`after` is called after each decision with its number. It can return True to end.
    `limit`: no new decision when this many US dollars are spent. The decision before can go a little over it."""
    wrong = 0
    while session.decisions < decisions:
        if limit is not None and spent() >= limit:
            session.body.stop("the cost limit is reached")
            show(f"    The limit of ${limit:g} is reached. The player stops here.")
            return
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
        elif session.waits_for_human and getattr(session.human, "gone", False):
            return                      # nobody is there to answer
        else:
            time.sleep(rest if session.waits_for_human else 0)
