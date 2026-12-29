"""Interact with one target after another, each time from the test save.

    python games/archolos/dev/try_interact.py "red-haired woman" Flora "man sitting in the next room" Rupert
"""
import fcntl
import pathlib
import subprocess
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from adapter import ROOT, adapter, has_choices, in_world, rows

from backseat.ports import Command
from backseat.world import World

(ROOT / "runs").mkdir(exist_ok=True)
lock = open(ROOT / "runs" / "player.lock", "w")
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
sensors, keys, blocks = adapter()
eye, act = sensors[0], next(b for b in blocks if b.verb == "interact")
eye.folder = ROOT / "runs" / f"tries-{time.strftime('%Y%m%d-%H%M%S')}"      # each look, to find mistakes
eye.folder.mkdir(parents=True)
right = 0
for target, name in zip(sys.argv[1::2], sys.argv[2::2]):
    for _ in range(6):                   # leave a conversation, which has no menu
        lines = rows(eye.screen.frame()) if has_choices(eye.screen.frame()) else None
        if lines:
            for _ in range((len(lines) - 1 - lines.index(max(lines)))):
                keys.press("Down"); time.sleep(0.2)
            keys.press("Return")
        elif in_world(eye.screen.frame()):
            break
        time.sleep(1.5)
    subprocess.run([str(ROOT / "games/archolos/dev/load_test.sh")], capture_output=True)
    start, before = time.monotonic(), len(eye.eyes.calls)
    eye.stale, eye.new, eye.boxes, eye.trace, eye.reading, eye.looking = True, [], [], [], [], None
    world = World(sensors)
    things = eye.read() and eye.things
    a = eye.eyes.ask(eye.screen.frame(), f"Which of these is: {target}? {list(things)}", {
        "type": "object", "additionalProperties": False, "required": ["name"], "properties": {"name": {"enum": list(things)}}})
    looked = time.monotonic()
    run, r = act.start(Command("interact", {"target": a["name"]}), world.for_mind()), None
    while (r := run.poll()) is None:
        time.sleep(0.012)
    ok = f"with {name}" in r.reason
    right += ok
    print([round(c["ms"] / 1000, 1) for c in eye.eyes.calls[before:]], "RIGHT" if ok else "WRONG", "|", a["name"], "->", r.status.value, r.reason, f"| {time.monotonic() - looked:.0f} s,",
          len(eye.eyes.calls) - before - 2, "looks", flush=True)
    for s, f in eye.trace:
        print("    ", s)
    if eye.trace:
        cv2.imwrite(str(ROOT / f"runs/interact-{name}.png"), np.vstack([cv2.resize(f, None, fx=0.5, fy=0.5) for _, f in eye.trace]))
print(right, "of", len(sys.argv[1::2]))
