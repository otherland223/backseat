"""Merge several sensors into one picture, and keep secrets away from the mind.

@relation(R-SEE-1, R-SEE-2, scope=file)
"""
from __future__ import annotations

import re

from .ports import Access, Event, Fact, Sensor


def plain(text: str) -> str:
    words = re.findall(r"[^\W_]+", str(text).lower())
    return f" {' '.join(words)} "


class View:
    def __init__(self, facts: dict[str, Fact]):
        self.facts = facts

    def get(self, key, default=None):
        fact = self.facts.get(key)
        return default if fact is None else fact.value

    def as_dict(self) -> dict:
        return {k: f.value for k, f in sorted(self.facts.items())}


class World:
    """Sensors are listed best first. Higher confidence wins, then list order."""

    def __init__(self, sensors: list[Sensor]):
        self.sensors = sensors
        self._known: set[str] = set()

    def learn(self, text: str) -> None:
        """The player saw, heard or was told this."""
        self._known.add(plain(text))

    def knows(self, name: str) -> bool:
        name = plain(name)
        return bool(name.strip()) and any(name in text for text in list(self._known))      # the human can speak at the same time

    def _merge(self, player_only: bool) -> View:
        best: dict[str, Fact] = {}
        for sensor in self.sensors:
            for fact in sensor.read():
                if player_only and fact.access is not Access.PLAYER:
                    continue
                if fact.key not in best or fact.confidence > best[fact.key].confidence:
                    best[fact.key] = fact
        return View(best)

    def shown(self) -> list:
        """What the encoders give to the mind beside the facts: observations with a picture or with numbers.

        @relation(R-STUDY-8, scope=function)
        """
        return [o for sensor in self.sensors for o in getattr(sensor, "shown", list)() if o.picture or o.numbers]

    def for_mind(self) -> View:
        view = self._merge(player_only=True)
        for key, fact in view.facts.items():
            self.learn(key)
            if isinstance(fact.value, str):
                self.learn(fact.value)
        return view

    def for_skills(self) -> View:
        return self._merge(player_only=False)

    def events(self) -> list[Event]:
        """What the player could notice. The same line from two sensors counts once per call."""
        seen, out = set(), []
        for sensor in self.sensors:
            for event in sensor.events():
                if event.access is Access.PLAYER and (event.kind, event.text) not in seen:
                    self.learn(event.text)
                    seen.add((event.kind, event.text))
                    out.append(event)
        return out
