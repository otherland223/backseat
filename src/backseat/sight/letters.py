"""Reads lines of text in a picture with a small trained model on this computer, in a few hundredths of a second.

It is a quick helper beside the language model and knows no game. It says how sure it is of each line,
so that whoever calls it can ask the language model about a doubtful one.

@relation(R-SEE-5, scope=file)
"""
from __future__ import annotations

import logging
import threading

import cv2
import numpy as np

SURE = 0.85


def spans(on, least: int = 6) -> list[tuple[int, int]]:
    """From where to where the lines go. `on`: for each row of the picture, whether it has letters."""
    out, start = [], None
    for y, there in enumerate([*on, False]):
        if there and start is None:
            start = y
        elif not there and start is not None:
            if y - start >= least:
                out.append((start, y))
            start = None
    return out


class Letters:
    def __init__(self):
        from rapidocr import RapidOCR           # only when it is used, because loading takes a second
        self._model, self._lock = RapidOCR(), threading.Lock()
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)

    def line(self, picture) -> tuple[str, float]:
        """The text of one line, and how sure it is, from 0 to 1."""
        ink = np.flatnonzero((picture.max(2) > 110).any(0))
        if not len(ink):
            return "", 0.0
        cut = picture[:, max(ink[0] - 8, 0):ink[-1] + 10]
        with self._lock:
            r = self._model(cv2.resize(cut, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
        return (r.txts[0].strip(), float(r.scores[0])) if r.txts else ("", 0.0)

    def find(self, picture) -> tuple[list[str], list[float]]:
        """Looks itself where text is, and reads it. Returns the texts, and how sure each is."""
        with self._lock:                        # the package keeps its last mode, so each call names all of it
            r = self._model(cv2.resize(picture, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), use_det=True, use_cls=False, use_rec=True)
        return [str(t) for t in r.txts or ()], [float(s) for s in r.scores or ()]

    def lines(self, picture, places: list[tuple[int, int]], edge: int = 4) -> list[str] | None:
        """The text of each line, or None when one of them is doubtful."""
        out = []
        for a, b in places:
            text, sure = self.line(picture[max(a - edge, 0):b + edge])
            if not text or sure < SURE:
                return None
            out.append(text)
        return out


def letters() -> Letters | None:
    """The reader, or None when the package `rapidocr` is not installed."""
    try:
        return Letters()
    except ImportError:
        return None
