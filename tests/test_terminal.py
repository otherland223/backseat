"""The human at the terminal, and the loop around a session."""
import dataclasses
import pathlib
import signal
import subprocess
import sys
import threading
import time

import pytest
from fakegame import Game, engine_adapter
from test_core import make

from backseat import claude_cli
from backseat.claude_cli import ModelError, NotInstalled
from backseat.gate import Decision
from backseat.loop import play
from backseat.ports import Command
from backseat.terminal import Terminal

TWO = Decision("story", (Command("choose", {"index": 0}), Command("choose", {"index": 1})), choice=1, why="hm")


def terminal():
    _, s, _ = make(engine_adapter)
    t = Terminal(show=lambda x: None)
    t.session = s
    return t, s


@pytest.mark.parametrize("typed, answer", [(["1"], 0), (["9", "2"], 1), ([""], 1), (["ask him why"], "ask him why")])
def test_an_answer_is_a_number_own_words_or_enter(typed, answer):
    """@relation(R-ASK-1, scope=function)"""
    t, _ = terminal()
    got = []
    asking = threading.Thread(target=lambda: got.append(t.ask(TWO, lambda: None)))
    asking.start()
    while not t._asked:
        time.sleep(0.001)
    for line in typed:
        t.hear(line)
    asking.join(5)
    assert got == [answer]


def test_a_question_shows_the_lines_of_the_dialogue():
    """@relation(R-ASK-1, scope=function)"""
    t, s = terminal()
    shown, s.last_seen = [], {"dialogue.choices": ("I will help", "Not my problem")}
    t.show = shown.append
    t.ask(TWO, lambda: 0.01)
    assert '1  "I will help"' in shown[1] and "its own choice" in shown[2]


def test_no_answer_and_nobody_there():
    """@relation(R-ASK-1, scope=function)"""
    t, _ = terminal()
    assert t.ask(TWO, lambda: 0.01) is None
    t.closed = True
    assert t.ask(TWO, lambda: None) is None                 # does not wait for ever


def test_words_count_without_a_question_and_stop_means_stop():
    """@relation(R-STEER-4, scope=function)"""
    t, s = terminal()
    assert not s.helped
    t.hear("go to the farmer")
    s.turn()
    assert "go to the farmer" in s.mind.saw[-1].human_said and s.helped
    n = s.decisions
    t.hear("stop")
    s.turn()
    assert s.decisions == n and s.paused
    t.hear("go on")
    s.turn()
    assert s.decisions == n + 1 and s.mind.saw[-1].human_said == ["go on"]


def test_the_loop_tries_again_after_a_bad_answer_but_not_for_ever():
    """@relation(R-MIND-2, scope=function)"""
    _, s, _ = make(engine_adapter, preset="watch")
    good, bad = s.mind.decide, [1, 1]

    def decide(situation):
        if bad:
            bad.pop()
            raise ModelError("nonsense")
        return good(situation)
    s.mind.decide = decide
    numbers = []
    play(s, 2, numbers.append, lambda t: None, rest=0)
    assert numbers == [1, 2]
    bad[:] = [1] * 9
    with pytest.raises(ModelError):
        play(s, 5, show=lambda t: None, rest=0)
    assert len(bad) == 6


def test_a_last_direction_is_still_heard_when_the_keyboard_is_closed():
    """@relation(R-STEER-4, scope=function)"""
    _, s, _ = make(engine_adapter, preset="watch")
    s.human = Terminal(show=lambda x: None)
    s.human.closed = True
    good, first = s.mind.decide, [1]

    def decide(situation):
        if first:
            first.pop()
            s.say("be careful")                          # while it thinks, and then the input ends
        return good(situation)
    s.mind.decide = decide
    play(s, 3, show=lambda t: None, rest=0)
    assert s.decisions == 3 and any("be careful" in x.human_said for x in s.mind.saw)


def test_the_player_hears_that_its_action_broke_off():
    """@relation(R-MIND-2, scope=function)"""
    _, s, _ = make(engine_adapter, preset="watch")
    run, broken = s.body.run, [1]

    def fails(*a):
        if broken:
            broken.pop()
            raise ModelError("the eyes gave no answer")
        return run(*a)
    s.body.run = fails
    play(s, 2, show=lambda t: None, rest=0)
    assert "broke off" in str(s.mind.saw[1].news) and "broke off" in str(s.diary.recent(9))


def test_own_words_are_no_permission_but_they_are_heard():
    """@relation(R-STEER-4, R-SKILL-4, scope=function)"""
    t, s = terminal()
    got = []
    asking = threading.Thread(target=lambda: got.append(t.approve(type("R", (), {"name": "n", "about": "a"}))))
    asking.start()
    while not t._asked:
        time.sleep(0.001)
    t.hear("wait, do not attack him")
    asking.join(5)
    s.turn()
    assert got == [False] and s.mind.saw[-1].human_said == ["wait, do not attack him"]


def test_the_human_can_speak_while_the_player_looks_up_a_name():
    """@relation(R-STEER-4, scope=function)"""
    _, s, _ = make(engine_adapter)
    stop, wrong = [], []

    def look_up():
        try:
            while not stop:
                s.world.knows("nobody"), s.goals.for_mind(), s.show()
        except RuntimeError as e:
            wrong.append(e)
    t = threading.Thread(target=look_up)
    t.start()
    for i in range(400):
        s.say(f"word {i}")
    stop.append(1)
    t.join(5)
    assert not wrong


def test_the_loop_ends_when_nobody_can_answer():
    """@relation(R-ASK-1, scope=function)"""
    _, s, _ = make(engine_adapter, preset="director")
    good = s.mind.decide
    s.mind.decide = lambda x: dataclasses.replace(good(x), category="moral")
    s.human = Terminal(show=lambda x: None)
    s.human.closed = True
    play(s, 3, rest=0)
    assert s.decisions == 0


def test_a_broken_block_leaves_no_key_down():
    """@relation(R-STEER-1, scope=function)"""
    game = Game()
    _, s, keys = make(lambda _: engine_adapter(game), preset="watch")
    before = s.body.device.released

    def broken():
        raise ModelError("the eyes failed")
    with pytest.raises(ModelError):
        s.body.run(Command("go_to", {"target": "farmer"}), broken)
    assert s.body.device.released > before


@pytest.mark.parametrize("stop", [False, True])
def test_the_program_can_end_while_it_listens_to_the_keyboard(stop):
    """@relation(R-STEER-4, scope=function)"""
    code = """
import signal, sys, time, types
from backseat.terminal import Terminal
signal.signal(signal.SIGTERM, lambda *_: sys.exit(3))
heard = []
Terminal(show=lambda t: None).join(types.SimpleNamespace(say=heard.append))
while not heard: time.sleep(0.01)
print(heard[0], flush=True)
if len(sys.argv) > 1: time.sleep(30)
"""
    p = subprocess.Popen([sys.executable, "-c", code, *["wait"] * stop], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                         env={"PYTHONPATH": str(pathlib.Path(__file__).parents[1] / "src")})
    try:
        p.stdin.write("hello\n")
        p.stdin.flush()                                  # and the keyboard stays open
        assert p.stdout.readline() == "hello\n"
        if stop:
            p.send_signal(signal.SIGTERM)
        assert p.wait(5) == (3 if stop else 0)
    finally:
        p.kill()
        p.communicate()


def test_what_goes_wrong_with_the_program_is_said_clearly(monkeypatch, tmp_path):
    """@relation(R-MIND-2, scope=function)"""
    def ask(timeout=5):
        return claude_cli.ask("s", "p", {}, "m", "low", str(tmp_path), timeout)
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(NotInstalled, match="not installed"):
        ask()
    program = tmp_path / "claude"
    for text, error in (("echo nothing", "no usable answer"), ("exec /bin/sleep 5", "no answer after"),
                        ("""echo '{"type":"result","result":"Please log in"}'""", "Please log in")):
        program.write_text(f"#!/bin/sh\n{text}\n")
        program.chmod(0o755)
        with pytest.raises(ModelError, match=error):
            ask(0.5)
    program.write_text("""#!/bin/sh\necho '{"type":"result","structured_output":{"a":1},"total_cost_usd":2,"duration_ms":3}'\n""")
    assert ask() == ({"a": 1}, {"cost": 2, "ms": 3})


def test_the_player_stops_at_the_cost_limit_and_says_so():
    """@relation(R-QUA-2, scope=function)"""
    _, s, _ = make(engine_adapter, preset="watch")
    said = []
    play(s, 10, show=said.append, rest=0, spent=lambda: s.decisions * 0.01, limit=0.03)
    assert s.decisions == 3 and "limit of $0.03 is reached" in said[-1]
