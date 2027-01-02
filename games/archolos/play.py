"""Claude plays Archolos by looking at the screen: uv run games/archolos/play.py --turns 20 --preset coop

Type at any time to give a direction. "stop" stops it."""
import argparse
import fcntl
import json
import signal
import shutil
import sys
import threading
import time

from adapter import ENCODERS, ROOT, adapter, air, has_choices, health, in_world, paused, window
from fight import Guard, attacked
from hands import Hands, listen
from overlay import Overlay
from saves import AutoSave, GoodSave, SaveBefore, keep_old_save
from Xlib.error import ConnectionClosedError, XError

from backseat import record
from backseat.body import Body
from backseat.character import Character
from backseat.claude_cli import ModelError, NotInstalled
from backseat.claude_mind import ClaudeMind
from backseat.gate import PRESETS, Gate, seconds
from backseat.loop import play
from backseat.memory import Diary, DiarySearch, NoMemory
from backseat.notebook import METHODS, Cards, Logbook, Notebook
from backseat.ports import Access, Event
from backseat.session import Session
from backseat.setup import Setup
from backseat.skills import SelfModification, SkillBook
from backseat.terminal import Terminal
from backseat.watch.link import Link
from backseat.world import World

NOTES = """The hero is called Marvin. When a text on the screen begins with Marvin, the hero himself is speaking or thinking.
You see the world as a list of things in view, made from the picture.
go_to(target): walk to a thing in view. interact(target): walk there, then talk to it, take it or use it.
choose(say): answer in a dialogue with one of the lines in dialogue.choices, in its own words. A line that only ends the talk, like END, is an answer too. turn(direction): look left, right or around.
follow(target): go on along a way until something new comes into view or it ends.
search(look_for, along): look for something that is not in view, along a way. Say in look_for what it looks like. He walks far, past all
that is not it, and stops when he finds it or the way ends.
go_with(target): stay with a person who walks, until he stands still. For somebody who leads the way or who said where he goes.
When hero.in_water is true, he swims, and follow takes him to the nearest land.
The game is saved by itself every few decisions, so you do not have to think about it. load_game(): only when the hero is dead, goes on from the newest save.
go_back(): goes back to the save from when something last happened, whenever you want, also when the hero is dead. What happened since then is undone, and you keep what you know.
Its save is never newer than the one of load_game(), and often older.
swim_up(): under water the hero has a little air, hero.air_percent, and drowns when it is empty.
fight(target): go to an animal and fight it, until one of the two is down. A program does the hits and the jumps. You only decide
whether to fight. With bare hands the hero beat a young scavenger, the weakest one, in 4 of 5 tries, when he began the fight himself.
Animals are faster than he is. While you think and an animal is near,
he stands ready and defends himself. He cannot fight people yet.
read_quests(): open the quest log of the game, which pauses it. The game shows "New entry" when something was written there. You then read what it says.
look_in_bag(): what the hero carries and what each thing does. use(item): eat, drink, wield or light it. Food heals a little,
a weapon has to be wielded once before it helps in a fight, and a torch gives light. The game goes on meanwhile.
take_all(), close_window(): when a chest or a dead body is open. Taking what belongs to somebody can be theft.
trail.*: counted from the hero's own steps and turns, so only about right, and less so the farther he walked. Where places lie that he was at, and trail.been_here_before
when he stands where he stood before. After about 120 steps he has lost his bearings, and it says so.
quest_log.*: the newest entry of each open quest, as you last read it. The hero himself has written it, so it says what he set out to do.
When the game shows a page, the game itself speaks. When it says that the story is broken, only go_back() helps.
trail.ways_taken: the ways you took, where they began and ended, and what was there.
Names of people appear when the hero stands before them."""
# Advice is no manual: it tells how to play well. It can be left out, to see what the player finds out itself.
ADVICE = """Advice for this game:
- follow is the best command to get far. Before a search, think where such a thing would be, and which ways are left to try.
- Open sea leads nowhere. Under water, swim up at once.
- A weapon would help much. Running away from an animal that attacks does not help. Not seen by it is best.
- Most people are no enemies: who travels with the hero is a friend, and a stranger is somebody to talk to. An enemy shows itself by attacking.
- Read the quest log after "New entry", or when you do not know what to do.
- When the hero stands where he stood before, this way was a circle, and another way is better. What is out of view may still be there.
- This is a story game. The story goes on through people: what they say tells where to go and what to do, and the quest log keeps it.
  When the hero has agreed to go somewhere with somebody, find that person and go with him. When you do not know the way, ask people, or go with one who knows it."""

AFTER_A_BLOW = 10         # seconds. A save in the middle of a fight brings him back into it
MEMORIES = {m.name: m for m in (NoMemory, DiarySearch, Notebook, Cards, Logbook)}
# Each part of the concept and its values. A setup in setups/ names all of them.
SETUP = Setup({
    "player": {"model": str, "effort": ["low", "medium", "high"], "neutral": bool},
    "encoder": {"names": list(ENCODERS), "model": str, "journal": bool, "trail": bool, "bag": bool},
    "memory": {"store": list(MEMORIES), "method": list(METHODS), "recent": int, "notes_apart": bool},
    "actions": {"chosen_words": bool, "quest_news": bool, "search": bool, "tracks": bool},
    "gate": {"preset": list(PRESETS), "wait": (int, float, str), "wait_big": (int, float, str)},
    "helps": {"hints": bool, "advice": bool},
    "learning": {"self_modification": [m.value for m in SelfModification], "own_method": bool},
}, ROOT / "setups")

p = argparse.ArgumentParser()
p.add_argument("--turns", type=int, default=8)
p.add_argument("--heard", default="", help="a line of the game from before the saved start")
p.add_argument("--setup", default="cinema", metavar="NAME", help=f"a named set of all values, or the path of such a file. There are: {', '.join(SETUP.names())}")
p.add_argument("--set", nargs="+", default=[], metavar="PART.NAME=VALUE", help="change values of the setup for this run, for example memory.store=none")
p.add_argument("--show-setup", action="store_true", help="print each value of the setup and stop")
p.add_argument("--grown", metavar="RUN", help="the player brings along from this run what it noted about how to play, and its character")
p.add_argument("--go-on", metavar="RUN", help="play this run further, with all its memories, for example archolos-20261229-151042")
p.add_argument("--silent", action="store_true", help="do not write what it thinks, only its questions")
p.add_argument("--limit", type=float, metavar="USD", help="stop when this part of the run cost so much, at API prices")
p.add_argument("--save-game", default="unknown", help="the save game from which this run starts")
a = p.parse_args()
try:
    c = SETUP.load(a.setup)
    for wish in a.set:
        SETUP.change(c, wish)
    told = SETUP.told(a.setup, c)
except ValueError as e:
    sys.exit(str(e))
if a.show_setup:
    print(SETUP.line(told), *(f"  {k} = {v}" for k, v in SETUP.flat(c).items()), sep="\n")
    sys.exit()

(ROOT / "runs").mkdir(exist_ok=True)
lock = open(ROOT / "runs" / "player.lock", "w")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # two players would press keys against each other
except BlockingIOError:
    raise SystemExit("another player is already running")


def end(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)             # a second one must not cut off the cleaning up
    sys.exit(1)


signal.signal(signal.SIGTERM, end)                            # so that all keys are released
signal.signal(signal.SIGINT, signal.default_int_handler)
try:
    sensors, keys, blocks = adapter(c["encoder"]["model"], [k for k, on in c["actions"].items() if not on], c["encoder"]["names"],
                                    c["encoder"]["journal"], c["encoder"]["trail"], c["encoder"]["bag"])
except ValueError as e:
    sys.exit(str(e))
if paused(sensors[0].screen.frame()):                     # else he plays against a menu, and learns nonsense from it
    sensors[0].screen.hold("Escape")
    time.sleep(1)
saved_at_start = in_world(f := sensors[0].screen.frame()) and air(f) is None      # never save a hero who drowns
if saved_at_start:
    keep_old_save()
    keys.press("F5")                                      # so that a death never goes back to an older story
    time.sleep(2.5)
if a.heard:
    sensors[0].new.append(Event("dialogue", a.heard, "screen", access=Access.PLAYER))
world, mind, start = World(sensors), ClaudeMind(c["player"]["model"], effort=c["player"]["effort"]), time.monotonic()
folder = ROOT / "runs" / (a.go_on or f"archolos-{time.strftime('%Y%m%d-%H%M%S')}")
folder.mkdir(parents=True, exist_ok=bool(a.go_on))
sensors[0].folder, sensors[0].looks = folder, len(list(folder.glob("look-*.jpg")))
(record.go_on if a.go_on else record.write)(folder, program=record.program_version(ROOT / "src", ROOT / "games", ROOT / "setups"), model=c["player"]["model"], settings=vars(a), setup=told,
             memory=c["memory"]["store"], skills=[], save_game=a.save_game, helped=None)
human, memory, diary, character = Terminal(), MEMORIES[c["memory"]["store"]](), Diary(str(folder / "diary.sqlite")), Character(on=not c["player"]["neutral"])
for e in diary.replay():
    memory.observe(e)
if a.grown and not a.go_on:
    before = ROOT / "runs" / a.grown
    if hasattr(memory, "grown_from"):
        for data in memory.grown_from(Diary(str(before / "diary.sqlite")).replay()):
            e = Event("note", f"brought along [how to play]: {data['text']}", "ai", data)
            diary.add(e)
            memory.observe(e)
    if (before / "character.json").exists():
        (folder / "character.json").write_text((before / "character.json").read_text())
# Its own way of taking notes goes on, in the same run and in a later one
method = METHODS[c["memory"]["method"]]
if c["learning"]["own_method"]:
    if a.grown and not a.go_on and (old := [e for e in Diary(str(ROOT / "runs" / a.grown / "diary.sqlite")).replay() if e.kind == "method"]):
        diary.add(Event("method", f"brought along: {old[-1].data['text']}", "ai", old[-1].data))
    method = ([method] + [e.data["text"] for e in diary.replay() if e.kind == "method"])[-1]
if (folder / "character.json").exists():
    character.load((folder / "character.json").read_text())
    character.on = not c["player"]["neutral"]
s = Session(world, Body(blocks, keys, world, SkillBook(SelfModification(c["learning"]["self_modification"]))), mind, human,
            Gate(c["gate"]["preset"], wait=seconds(c["gate"]["wait"]), wait_big=seconds(c["gate"]["wait_big"])),
            memory, diary, lambda t: print("   ", t, flush=True),
            on_tick=lambda: time.sleep(0.012), game_notes=NOTES + ("\n\n" + ADVICE if c["helps"]["advice"] else ""), character=character, recent=c["memory"]["recent"], hints=c["helps"]["hints"],
            notes_apart=c["memory"]["notes_apart"], method=method, own_method=c["learning"]["own_method"], keep=lambda situation: record.seen(folder, situation))
s.silent, link, boxes, no_hands, guard = a.silent, None, None, threading.Event(), None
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
    good, earlier = GoodSave(folder, s.progress), SaveBefore(folder)
    trail = folder / "trail.json"
    if trail.exists():
        eye.trail.restore(json.loads(trail.read_text()))
    if saved_at_start:
        eye.trail.saved()

    def bring_back():
        good.bring_back()
        earlier.there = False                              # it belongs to the time that he leaves now
        if "good" in eye.trail.saves:
            eye.trail.saves["last"] = eye.trail.saves["good"]
    eye.saved, eye.bring_back = good.saved, bring_back

    def save_before():
        if not earlier.bring_back():
            return False
        eye.trail.saves["last"] = eye.trail.saves["before"]
        return True
    eye.save_before = save_before
    eye.can_bring_back = good.place.exists                # whether and when to go back is for the player to decide
    if saved_at_start and good.saved():
        eye.trail.saved("good")
    s.on_controls, eye.answered = eye.controls, s.hand_back
    hands = Hands(s, lambda: has_choices(eye.screen.frame()))
    threading.Thread(target=listen, args=(eye.screen.name, eye.screen.own, hands.pressed, no_hands), daemon=True).start()
    boxes = Overlay(eye.screen.name, eye.screen.wayland, hands)
    print("    " + SETUP.line(told))
    print("    In the game: any key to play yourself, F10 to give the controls back, F2 to tell it something, F3 for its thoughts.")

    def is_safe():
        f = eye.screen.frame()
        return (s.body.owner == "ai" and in_world(f) and air(f) is None and (health(f) or 0) > 0.1
                and not has_choices(f) and window(f) is None and eye.alarm() is None
                and time.monotonic() - eye.hurt_at > AFTER_A_BLOW)      # else he dies again after loading

    def save():
        if guard.hands.locked():
            return
        before = health(eye.screen.frame()) or 0
        earlier.keep()
        keys.press("F5")
        time.sleep(2.5)
        if (health(eye.screen.frame()) or 0) < before - 0.02:      # he was hurt just now: this save is worth nothing
            earlier.bring_back()
            return
        if "last" in eye.trail.saves:
            eye.trail.saves["before"] = eye.trail.saves["last"]
        eye.trail.saved()
        eye.stood_at = time.monotonic()
        if good.saved():
            eye.trail.saved("good")
    auto = AutoSave(s.progress, save, is_safe)

    # The guard: while nobody holds the keys, he defends himself. An action waits until he is done.
    busy, act = threading.Event(), s.body.run

    def run(*args):
        busy.set()
        try:
            if args[0].verb == "fight" and is_safe():         # a lost fight then costs only the fight
                save()
            with guard.hands:
                return act(*args)
        finally:
            busy.clear()
    s.body.run = run

    def tell(text):
        print(f"    {text}", flush=True)
        eye.new.append(attacked(text))
        eye.stale, eye.looking = True, None
        s.body.stop("the hero was attacked, so everything looks different now")      # the decision was for another moment
    guard = Guard(lambda: eye.feels(health(eye.screen.frame())), lambda: not busy.is_set() and s.body.owner == "ai" and not s.paused,
                  eye.alarm, lambda ready, begun: eye.defend(25.0, 0, begun) if ready else eye.defend(), tell, lambda: s.body.stops)
    if eye.reader:
        guard.start()

    def after(n):
        auto.after_decision()
        calls = mind.calls + sensors[0].eyes.calls
        record.add(folder, calls=len(calls), usd=record.spent(calls))
        (folder / "character.json").write_text(character.dump())
        trail.write_text(json.dumps(eye.trail.snapshot()))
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
    if guard:
        guard.over.set()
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
