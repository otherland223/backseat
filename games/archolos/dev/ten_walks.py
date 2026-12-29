"""Walk to the things of a list, each time from the saved start: python games/archolos/dev/ten_walks.py LIST.json 0 5"""
import json
import pathlib
import subprocess
import sys
import time

import cv2
import numpy as np
from try_walk import ROOT, Screen, walk

things = json.loads(pathlib.Path(sys.argv[1]).read_text())["things"]
start, rows = cv2.imread(str(ROOT / "runs/look0.png")), []
for i in range(int(sys.argv[2]), int(sys.argv[3])):
    t = things[i]
    subprocess.run([str(ROOT / "games/archolos/dev/load_test.sh")], capture_output=True)
    s = Screen()
    for _ in range(30):                 # until the camera stands as in the picture of the list
        if np.abs(s.frame()[150:500, 250:].astype(int) - start[150:500, 250:]).mean() < 6:
            break
        time.sleep(0.2)
    print(i, t["name"], end=": ", flush=True)
    walk(s, t["floor_x"], t["floor_y"])
    f = start.copy(); cv2.circle(f, (t["floor_x"], t["floor_y"]), 16, (0, 255, 0), 4)
    e = s.frame(); cv2.putText(e, f"{i} {t['name'][:45]}", (20, 60), 0, 1.1, (0, 255, 255), 2)
    rows.append(np.hstack([cv2.resize(x, None, fx=0.42, fy=0.42) for x in (f, e)]))
cv2.imwrite(str(ROOT / f"runs/walks-{sys.argv[2]}.png"), np.vstack(rows))
