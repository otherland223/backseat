"""The permanent diary, and the first two memories to compare.

@relation(R-MEM-1, R-MEM-2, R-MEM-3, R-MEM-8, scope=file)
"""
from __future__ import annotations

import json
import re
import sqlite3
import time

from .ports import Access, Event


class Diary:
    """Append-only record of what happened. The source of truth for every memory."""

    def __init__(self, path: str = ":memory:", clock=time.time):
        self.clock = clock
        # The human speaks from another thread. Session lets only one of them write.
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("create table if not exists event"
                        "(id integer primary key, at real, kind text, text text, source text, data text)")

    def add(self, e: Event) -> int:
        with self.db:
            return self.db.execute(
                "insert into event(at, kind, text, source, data) values(?,?,?,?,?)",
                (self.clock(), e.kind, e.text, e.source, json.dumps(e.data, default=str))).lastrowid

    def times(self) -> list[float]:
        return [t for t, in self.db.execute("select at from event order by id")]

    def recent(self, limit: int = 12, without: tuple = ()) -> list[str]:
        """The last events. `without`: kinds that the player has before its eyes in another place already.

        @relation(R-SEE-6, scope=function)
        """
        rows = self.db.execute(f"select source, kind, text from event where kind not in ({','.join('?' * len(without))}) "
                               "order by id desc limit ?", (*without, limit))
        return [f"[{s}/{k}] {t}" for s, k, t in reversed(rows.fetchall())]

    def replay(self) -> list[Event]:
        rows = self.db.execute("select kind, text, source, data from event order by id")
        return [Event(k, t, s, json.loads(d), Access.PLAYER) for k, t, s, d in rows]


class NoMemory:
    """The control: whatever it still knows comes from the model itself."""
    name = "none"

    def observe(self, event): pass
    def recall(self, query, limit=5): return []
    def maintain(self, trigger): pass
    def show(self): return []
    def snapshot(self): return b""
    def restore(self, data): pass


class DiarySearch:
    """Keyword search over raw events, with no stored conclusions."""
    name = "diary-search"

    def __init__(self):
        self.items: list[str] = []
        self._index()

    def _index(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("create virtual table item using fts5(text)")
        self.db.executemany("insert into item(rowid, text) values(?,?)",
                            enumerate(self.items, 1))

    def observe(self, event):
        self.items.append(f"[{event.source}/{event.kind}] {event.text}")
        self.db.execute("insert into item(rowid, text) values(?,?)",
                        (len(self.items), self.items[-1]))

    def recall(self, query, limit=5):
        words = re.findall(r"\w+", query)
        if not words:
            return []
        match = " OR ".join(f'"{w}"' for w in words)
        rows = self.db.execute("select rowid, text from item where item match ? "
                               "order by rank limit ?", (match, limit))
        return [f"#{i} {t}" for i, t in rows]

    def maintain(self, trigger): pass
    def show(self):
        return [{"title": "Everything that happened", "about": "It keeps each event as it was and draws no conclusions. "
                 "For a decision it looks for entries with the same words.",
                 "items": [{"text": t, "note": f"#{i}"} for i, t in enumerate(self.items, 1)]}]

    def snapshot(self): return json.dumps(self.items).encode()

    def restore(self, data):
        self.items = json.loads(data)
        self._index()
