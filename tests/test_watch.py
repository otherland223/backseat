import http.client
import json
import subprocess
import sys
import threading
import time

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

from backseat.memory import Diary  # noqa: E402
from backseat.ports import Event  # noqa: E402
from backseat.watch.server import Live, make_server  # noqa: E402

NAME = "game-20260101-120000"


class Eye:
    def frame(self): return np.full((72, 128, 3), 90, np.uint8)


def closed():
    raise SystemExit("no game")


@pytest.fixture
def site(tmp_path):
    folder = tmp_path / NAME
    folder.mkdir()
    diary = Diary(str(folder / "diary.sqlite"))
    diary.add(Event("dialogue", "Farmer: hello"))
    diary.add(Event("decision", "talk {}: why", "ai", {"thought": "I talk", "category": "quest", "seen": {"x": 1},
                                                       "options": [["go_to", {"target": "Rupert"}]], "choice": 0}))
    cv2.imwrite(str(folder / "01.png"), Eye().frame())
    (tmp_path / "secret.txt").write_text("secret")
    servers = []

    def start(eye=Eye, **more):
        s = make_server(("127.0.0.1", 0), tmp_path, Live(eye, tmp_path / "last.jpg"), {"127.0.0.1"}, **more)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        servers.append(s)

        def get(path, method="GET", **headers):
            c = http.client.HTTPConnection(*s.server_address, timeout=5)
            c.request(method, path, headers=headers)
            r = c.getresponse()
            return r.status, r.read(3000 if path in ("/live", "/sound") else None)
        return get, diary
    yield start
    for s in servers:
        s.shutdown(); s.server_close()


def test_page_trials_and_events(site):
    """@relation(R-TELL-7, scope=function)"""
    get, diary = site()
    assert b"Backseat" in get("/")[1]
    assert json.loads(get("/trials")[1])["trials"][0]["decisions"] == 1
    e = json.loads(get(f"/events?trial={NAME}")[1])["events"]
    assert [x["kind"] for x in e] == ["dialogue", "decision"] and e[1]["thought"] == "I talk" and e[1]["turn"] == 1
    assert e[1]["action"] == "go to: Rupert"
    diary.add(Event("decision", "go {}: why", "ai"))
    new = json.loads(get(f"/events?trial={NAME}&after=2")[1])["events"]
    assert len(new) == 1 and new[0]["turn"] == 2
    assert get(f"/picture?trial={NAME}&turn=1")[1][:2] == b"\xff\xd8"


def test_live_picture_and_a_closed_game(site):
    """@relation(R-TELL-7, scope=function)"""
    get, _ = site()
    assert b"\xff\xd8" in get("/live")[1]
    assert json.loads(get("/trials")[1])["running"] is True
    get, _ = site(closed)
    time.sleep(0.1)
    assert json.loads(get("/trials")[1])["running"] is False


def test_a_new_viewer_soon_gets_a_picture(tmp_path):
    """@relation(R-TELL-7, scope=function)"""
    live = Live(lambda: Eye(), tmp_path / "last.jpg")
    time.sleep(0.5)                                      # nobody watches, so it rests
    number, since = live.number, time.monotonic()
    while live.next(number)[1] == number:
        assert time.monotonic() - since < 2
    live.stop()


def test_only_shows_trials_and_changes_nothing(site):
    """@relation(R-TELL-7, scope=function)"""
    get, _ = site()
    for bad in ("/secret.txt", "/../secret.txt", "/picture?trial=..&turn=1", "/events?trial=../x", "/picture?trial=" + NAME + "&turn=99"):
        assert get(bad)[0] == 404
    assert get("/", Host="evil.example")[0] == 403
    assert get("/", method="POST")[0] == 403


def test_sound_only_while_somebody_listens(site):
    """@relation(R-TELL-7, scope=function)"""
    started = []

    def recorder():
        started.append(subprocess.Popen([sys.executable, "-c", "import sys\nwhile True: sys.stdout.buffer.write(b'abcd' * 999)"],
                                        stdout=subprocess.PIPE))
        return started[-1]
    get, _ = site(open_sound=recorder)
    get("/")
    assert not started
    status, data = get("/sound")
    assert status == 200 and data[:8] == b"abcdabcd"
    assert started[0].wait(5) is not None          # the listener is gone, so the recorder ends
    get, _ = site()
    assert get("/sound")[0] == 503


def test_the_memory_can_be_read(site, tmp_path):
    """@relation(R-MEM-8, scope=function)"""
    get, _ = site()
    assert json.loads(get(f"/mind?trial={NAME}")[1]) == {"memory": None, "pages": []}      # an old trial
    (tmp_path / NAME / "mind.json").write_text(json.dumps({"memory": "x", "pages": [{"title": "Facts", "items": ["a"]}]}))
    assert json.loads(get(f"/mind?trial={NAME}")[1])["pages"][0]["items"] == ["a"]
    assert get("/mind?trial=../x")[0] == 404


def test_shows_what_the_player_is_doing(site, tmp_path):
    """@relation(R-TELL-7, scope=function)"""
    get, _ = site()
    assert json.loads(get(f"/events?trial={NAME}")[1])["doing"] == ""
    (tmp_path / NAME / "doing.txt").write_text("walks")
    assert json.loads(get(f"/events?trial={NAME}")[1])["doing"] == "walks"


def test_the_picture_thread_ends_with_the_program(tmp_path):
    """@relation(R-TELL-7, scope=function)"""
    code = ("import sys, pathlib, numpy as np, threading; from backseat.watch.server import Live\n"
            "class Eye:\n    def frame(self): return np.zeros((720, 1280, 3), np.uint8)\n"
            "import atexit; atexit.register(lambda: print(threading.active_count()))\n"
            "live = Live(Eye, pathlib.Path(sys.argv[1]) / 'last.jpg'); live.next(0)")
    r = subprocess.run([sys.executable, "-c", code, str(tmp_path)], capture_output=True, text=True, timeout=30)
    assert (r.returncode, r.stdout.strip()) == (0, "1"), r.stderr
