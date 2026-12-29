"""Start the page to watch: python games/watch.py --bind 127.0.0.1 [--host NAME]..."""
import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "games")]
from screen import Screen  # noqa: E402

from backseat.watch.server import Live, make_server  # noqa: E402


def open_sound():
    """What the invisible output of the game plays. Never another source, for example a microphone."""
    names = subprocess.run(["pactl", "list", "short", "sources"], capture_output=True, text=True).stdout.split()
    if "backseat.monitor" not in names:
        return None
    return subprocess.Popen(["parec", "-d", "backseat.monitor", "--format=s16le", "--rate=48000", "--channels=2",
                             "--latency-msec=40", "--property=node.dont-reconnect=true",
                             "--property=node.dont-fallback=true"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


p = argparse.ArgumentParser()
p.add_argument("--bind", default="127.0.0.1")
p.add_argument("--port", type=int, default=7490)
p.add_argument("--host", action="append", default=[], help="another name that the browser may use")
a = p.parse_args()
runs = ROOT / "runs"
runs.mkdir(exist_ok=True)
make_server((a.bind, a.port), runs, Live(Screen, runs / "last.jpg"), {a.bind, *a.host} | ({"localhost"} if a.bind == "127.0.0.1" else set()), open_sound).serve_forever()
