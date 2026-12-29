"""Claude plays Archolos by looking at the screen: uv run games/archolos/play.py --turns 20 --preset coop

Type at any time to give a direction. "stop" stops it."""
import argparse
import fcntl
import json
import pathlib
import signal
import shutil
import sys
import threading
import time

from adapter import ROOT, adapter, air, has_choices, in_world
from hands import Hands, listen
from overlay import Overlay
from Xlib.error import ConnectionClosedError, XError

from backseat import record
from backseat.body import Body
from backseat.character import Character
from backseat.claude_cli import ModelError, NotInstalled
from backseat.claude_mind import ClaudeMind
from backseat.gate import PRESETS, Gate, seconds
from backseat.loop import play
from backseat.memory import Diary, DiarySearch
from backseat.ports import Access, Event
from backseat.session import Session
from backseat.skills import SelfModification, SkillBook
from backseat.terminal import Terminal
from backseat.watch.link import Link
from backseat.world import World

SAVES = pathlib.Path.home() / ".local/share/Steam/steamapps/common/TheChroniclesOfMyrtana/saves_thechroniclesofmyrtana_motd"
NOTES = """The hero is called Marvin. When a text on the screen begins with Marvin, the hero himself is speaking or thinking.
You see the world as a list of things in view, made from the picture.
go_to(target): walk to a thing in view. interact(target): walk there, then talk to it, take it or use it.
choose(index): answer in a dialogue, index from 0. turn(direction): look left, right or around.
save_game(): takes two seconds. Do it before anything that can kill the hero, such as a new or dark place, an animal or
a fight, and after you reached something. load_game(): only when the hero is dead, goes on from the last save.
swim_up(): under water the hero has a little air, hero.air_percent, and drowns when it is empty. Do it at once.
The hero cannot fight yet, because you have no command for it. Keep away from animals and armed enemies.
read_quests(): open the quest log of the game, which pauses it. Do it when a message says that something was written there,
or when you do not know what to do. The quests then are in your goals, with the source game.
take_all(), close_window(): when a chest or a dead body is open. Taking what belongs to somebody can be theft.
What is out of view may still be there. Names of people appear when the hero stands before them."""

p = argparse.ArgumentParser()
p.add_argument("--turns", type=int, default=8)
p.add_argument("--preset", choices=list(PRESETS), default="watch", help="how often it asks you")
p.add_argument("--model", default="claude-haiku-5-5")
p.add_argument("--heard", default="", help="a line of the game from before the saved start")
p.add_argument("--neutral", action="store_true")
p.add_argument("--go-on", metavar="RUN", help="play this run further, with all its memories, for example archolos-20261229-151042")
p.add_argument("--wait", type=seconds, metavar="SECONDS", help="how long it waits for an answer, or 'always' (default)")
p.add_argument("--wait-big", type=seconds, metavar="SECONDS", help="the same for big decisions and for what cannot be undone")
p.add_argument("--silent", action="store_true", help="do not write what it thinks, only its questions")
p.add_argument("--limit", type=float, metavar="USD", help="stop when this part of the run cost so much, at API prices")
p.add_argument("--save-game", default="unknown", help="the save game from which this run starts")
a = p.parse_args()

(ROOT / "runs").mkdir(exist_ok=True)
lock = open(ROOT / "runs" / "player.lock", "w")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # two players would press keys against each other
except BlockingIOError:
    raise SystemExit("another player is already running")


def keep_old_save(most=5):
    """The game has only one quick save. Another run may have left its story there, so it is copied before it is replaced."""
    old = ROOT / "runs" / "saves"
    if (SAVES / "quicksave").exists():
        shutil.copytree(SAVES / "quicksave", old / time.strftime("%Y%m%d-%H%M%S"), dirs_exist_ok=True)
        for f in sorted(old.iterdir())[:-most]:
            shutil.rmtree(f)


def end(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)             # a second one must not cut off the cleaning up
    sys.exit(1)


signal.signal(signal.SIGTERM, end)                            # so that all keys are released
signal.signal(signal.SIGINT, signal.default_int_handler)
sensors, keys, blocks = adapter()
if in_world(f := sensors[0].screen.frame()) and air(f) is None:      # never save a hero who drowns
    keep_old_save()
    keys.press("F5")                                      # so that a death never goes back to an older story
    time.sleep(2.5)
if a.heard:
    sensors[0].new.append(Event("dialogue", a.heard, "screen", access=Access.PLAYER))
world, mind, start = World(sensors), ClaudeMind(a.model), time.monotonic()
folder = ROOT / "runs" / (a.go_on or f"archolos-{time.strftime('%Y%m%d-%H%M%S')}")
folder.mkdir(parents=True, exist_ok=bool(a.go_on))
sensors[0].folder, sensors[0].looks = folder, len(list(folder.glob("look-*.jpg")))
(record.go_on if a.go_on else record.write)(folder, program=record.program_version(ROOT / "src", ROOT / "games"), model=a.model, settings=vars(a),
             memory="diary-search", skills=[], save_game=a.save_game, helped=None)
human, memory, diary, character = Terminal(), DiarySearch(), Diary(str(folder / "diary.sqlite")), Character(on=not a.neutral)
for e in diary.replay():
    memory.observe(e)
if (folder / "character.json").exists():
    character.load((folder / "character.json").read_text())
    character.on = not a.neutral
s = Session(world, Body(blocks, keys, world, SkillBook(SelfModification.OFF)), mind, human, Gate(a.preset, wait=a.wait, wait_big=a.wait_big),
            memory, diary, lambda t: print("   ", t, flush=True),
            on_tick=lambda: time.sleep(0.012), game_notes=NOTES, character=character)
s.silent, link, boxes, no_hands = a.silent, None, None, threading.Event()
try:
    think = mind.decide

    def decide(situation):
        sensors[0].doing("thinks about what to do")
        d = think(situation)
        if boxes:
            boxes.thought = d.why
        return d
    mind.decide = decide
    human.join(s)
    link, eye = Link(folder, human, s), sensors[0]
    s.on_controls, eye.answered = eye.controls, s.hand_back
    hands = Hands(s, lambda: has_choices(eye.screen.frame()))
    threading.Thread(target=listen, args=(eye.screen.name, eye.screen.own, hands.pressed, no_hands), daemon=True).start()
    boxes = Overlay(eye.screen.name, eye.screen.wayland, hands)
    print("    In the game: any key to play yourself, F10 to give the controls back, F2 to tell it something, F3 for its thoughts.")

    def after(n):
        calls = mind.calls + sensors[0].eyes.calls
        record.add(folder, calls=len(calls), usd=record.spent(calls))
        (folder / "character.json").write_text(character.dump())
        (folder / "mind.json").write_text(json.dumps(s.show(), default=str))
        sensors[0].screen.save(str(folder / f"{n:02}.png"))
        print(f"\n--- {n}, {time.monotonic() - start:.0f} s, ${record.spent(calls):.3f}", flush=True)
    play(s, s.decisions + a.turns, after, spent=lambda: record.spent(mind.calls + sensors[0].eyes.calls), limit=a.limit)
except (ModelError, NotInstalled) as e:
    print(f"\n{e}")
except (XError, ConnectionClosedError):
    print("\nThe game was closed. It goes on from the last save.")
finally:
    no_hands.set()
    try:
        keys.release_all()
    except (XError, ConnectionClosedError):
        pass                                              # the game is closed, so no key is held
    if boxes:
        boxes.close()
    if link:
        link.close()
    (folder / "doing.txt").unlink(missing_ok=True)
    print("\nDIARY"); print(*s.diary.recent(200), sep="\n")
    calls = mind.calls + sensors[0].eyes.calls
    print(json.dumps({"calls": len(calls), "usd": round(sum(c["cost"] for c in calls), 4),
                      "mind_s": [round(c["ms"] / 1000, 1) for c in mind.calls],
                      "eyes_s": [round(c["ms"] / 1000, 1) for c in sensors[0].eyes.calls],
                      "character": s.character.show()}))
    record.add(folder, helped=s.helped, ended=time.time(), calls=len(calls), usd=record.spent(calls),
               eyes_s=[c["ms"] / 1000 for c in sensors[0].eyes.calls], mind_s=[c["ms"] / 1000 for c in mind.calls])
    for d in (mind.cwd, sensors[0].eyes.cwd):
        shutil.rmtree(d, ignore_errors=True)
