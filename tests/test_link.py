"""The viewer at the page answers, gives directions and says how long the player waits."""
import http.client
import json
import os
import threading
import time

import pytest

pytest.importorskip("cv2")

from fakegame import engine_adapter  # noqa: E402
from test_core import make  # noqa: E402

from backseat.gate import Decision, seconds  # noqa: E402
from backseat.ports import Command  # noqa: E402
from backseat.terminal import Terminal  # noqa: E402
from backseat.watch import link  # noqa: E402
from backseat.watch.server import make_server  # noqa: E402

NAME = "demo-20260101-120000"
TWO = Decision("story", (Command("choose", {"index": 0}), Command("choose", {"index": 1})), choice=1, why="hm")


@pytest.fixture
def page(tmp_path):
    """A player with a page: tell() sends like a browser, state() is what the page gets."""
    folder = tmp_path / NAME
    folder.mkdir()
    _, s, _ = make(engine_adapter)
    s.human = Terminal(show=lambda x: None)
    s.human.session, s.human.closed = s, True               # no keyboard, only the page
    player = link.Link(folder, s.human, s, every=0.01)
    server = make_server(("127.0.0.1", 0), tmp_path, None, {"127.0.0.1"})
    threading.Thread(target=server.serve_forever, daemon=True).start()
    here = f"http://127.0.0.1:{server.server_address[1]}"

    def tell(message, origin=here, trial=NAME):
        c = http.client.HTTPConnection(*server.server_address, timeout=5)
        c.request("POST", f"/tell?trial={trial}", json.dumps(message), {"Origin": origin} if origin else {})
        return c.getresponse().status
    yield s, tell, lambda: link.state(folder), folder, player
    player.close()
    server.shutdown()
    server.server_close()


def until(what, limit=5):
    end = time.monotonic() + limit
    while not (found := what()):
        assert time.monotonic() < end, "it did not happen"
        time.sleep(0.005)
    return found


def ask(s, patience=lambda: None):
    got = []
    t = threading.Thread(target=lambda: got.append(s.human.ask(TWO, patience)))
    t.start()
    return got, t


def test_a_question_is_answered_on_the_page(page):
    """@relation(R-TELL-10, R-ASK-7, scope=function)"""
    s, tell, state, *_ = page
    for text, answer in (("1", 0), ("", 1), ("ask him why", "ask him why")):
        got, t = ask(s)
        q = until(lambda: state()["question"])
        assert q["options"] == ["choose 0", "choose 1"] and q["own"] == 1 and q["until"] is None
        assert tell({"question": q["number"] - 1, "text": "2"}) == 200         # an answer to an older question
        assert tell({"question": q["number"], "text": text}) == 200
        t.join(5)
        assert got == [answer]
        until(lambda: not state()["question"])


def test_the_time_to_wait_can_change_while_it_asks(page):
    """@relation(R-ASK-4, scope=function)"""
    s, tell, state, *_ = page
    got, t = ask(s, lambda: s.gate.wait)
    until(lambda: state()["question"])
    time.sleep(0.05)
    assert not got
    assert tell({"wait": 1}) == 200
    until(lambda: state()["question"]["until"])
    t.join(5)
    assert got == [None] and s.gate.wait == 1
    assert "waits: 1 s" in str(s.diary.recent(9))
    tell({"wait": "always", "wait_big": 60, "preset": "director"})
    until(lambda: s.gate.preset == "director")
    assert (s.gate.wait, s.gate.wait_big) == (None, 60)


def test_the_time_stops_while_somebody_writes(page):
    """@relation(R-ASK-4, scope=function)"""
    s, tell, state, *_ = page
    got, t = ask(s, lambda: 1)
    q = until(lambda: state()["question"])
    tell({"hold": q["number"]})
    until(lambda: state()["question"]["until"] is None)
    t.join(1.3)
    assert not got
    tell({"question": q["number"], "text": "2"})
    t.join(5)
    assert got == [1]


def test_directions_and_stop_from_the_page(page):
    """@relation(R-TELL-6, R-STEER-4, scope=function)"""
    s, tell, state, *_ = page
    tell({"text": "go to the farmer"})
    until(lambda: s.helped)
    s.turn()
    assert "go to the farmer" in s.mind.saw[-1].human_said
    tell({"text": "stop"})
    until(lambda: state()["paused"])
    tell({"text": "go on"})
    until(lambda: not state()["paused"])


def test_only_the_page_itself_can_speak_and_only_to_a_running_player(page):
    """@relation(R-TELL-6, scope=function)"""
    s, tell, state, folder, player = page
    for origin in (None, "http://evil.example", "null"):
        assert tell({"text": "stop"}, origin) == 403
    assert tell({"text": "x"}, trial="../x") == 404
    for bad in ({}, [], "x", {"run": "x"}, {"text": 5}, {"text": "x" * 1001}, {"question": "1"}, {"question": True}):
        assert tell(bad) == 400
    assert tell({"text": "x" * 9000}) == 413
    assert not (folder / "inbox.jsonl").exists() and not s.helped
    with open(folder / "inbox.jsonl", "w") as f:                # nonsense does not stop the good ones
        f.write('nonsense\n{"wait": "soon"}\n{"wait": [1]}\n{"preset": "x"}\n{"text": "hello"}\n{"text": "half')
    until(lambda: s.helped)
    assert s.gate.wait is None and s.gate.preset == "coop" and "half" not in str(s.diary.recent(9))
    player.close()
    assert state() is None and s.human.gone and tell({"text": "x"}) == 409


def test_a_player_that_broke_off_is_not_shown_and_old_words_are_not_heard_again(page):
    """@relation(R-TELL-6, scope=function)"""
    s, _, state, folder, player = page
    link.tell(folder, {"text": "an old direction"})
    until(lambda: s.helped)
    player.close()
    s.helped = False
    link.Link(folder, s.human, s, every=0.01).close()
    assert not s.helped
    (folder / "player.json").write_text("{}")
    assert state() == {}
    os.utime(folder / "player.json", (1, 1))
    assert state() is None


@pytest.mark.parametrize("text", ["0", "-5", "nan", "inf", "soon", "90000"])
def test_a_time_to_wait_must_make_sense(text):
    """@relation(R-ASK-4, scope=function)"""
    with pytest.raises(ValueError):
        seconds(text)


def test_always_and_a_number():
    """@relation(R-ASK-4, scope=function)"""
    assert seconds("always") is None and seconds("60") == 60
