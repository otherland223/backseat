"""From a point on the floor in the picture to a direction and a distance, and back.

The camera looks over the shoulder of the hero, and both stand on the same flat floor. One unit
is the distance from the camera to the hero, so nothing about the game has to be known. All
values are measured once for each game, by turning and walking a little.

@relation(R-BODY-7, scope=file)
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class Camera:
    width: int
    height: int
    focal: float             # in pixels
    horizon: float           # y where the floor would end
    feet: float              # y of the hero's feet
    circle: float            # mouse steps for one full turn
    speed: float = 1.0       # units per second when running
    settle: float = 0.45     # seconds until the camera stands still after a turn

    def floor(self, x, y):
        """Position on the floor, seen from the hero: (to the right, forward)."""
        z = (self.feet - self.horizon) / np.maximum(np.asarray(y, float) - self.horizon, 1e-3)
        return (np.asarray(x, float) - self.width / 2) * z / self.focal, z - 1

    def picture(self, right, forward):
        """Where a position on the floor is in the picture."""
        z = np.asarray(forward, float) + 1
        return (self.width / 2 + self.focal * np.asarray(right, float) / z,
                self.horizon + (self.feet - self.horizon) / z)

    def after_turn(self, right, forward, steps):
        """The same position after the hero turned to the right by these mouse steps."""
        a = 2 * math.pi * steps / self.circle
        return (right * math.cos(a) - forward * math.sin(a), right * math.sin(a) + forward * math.cos(a))

    def aim(self, x, y) -> tuple[int, float] | None:
        """Mouse steps and distance to a point on the floor. None above the horizon, where
        there is no floor."""
        if y < self.horizon + 0.015 * self.height:
            return None
        right, forward = self.floor(x, y)
        angle = math.atan2(float(right), float(forward))
        return round(angle / (2 * math.pi) * self.circle), math.hypot(float(right), float(forward))
