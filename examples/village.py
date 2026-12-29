"""The demo: a tiny village with a farmer, his sheep and a wolf. No real game is needed.

    uv run examples/village.py --page                    # Claude plays, watch at http://localhost:7490
    uv run examples/village.py --page --mind rules       # the same without Claude: a few fixed rules play
    uv run examples/village.py --page --preset coop      # it asks you about people, quests and its character
"""
import argparse
import json
import pathlib
import shutil
import sys
import threading
import time

ROOT = pathlib.Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "examples")]

from fakegame import Do, Game, engine_adapter, screen_adapter  # noqa: E402
from village_picture import draw, save  # noqa: E402

from backseat import record  # noqa: E402
from backseat.body import Body  # noqa: E402
from backseat.claude_cli import ModelError, NotInstalled  # noqa: E402
from backseat.claude_mind import ClaudeMind  # noqa: E402
from backseat.gate import PRESETS, Decision, Gate, Level, seconds  # noqa: E402
from backseat.loop import play  # noqa: E402
from backseat.memory import Diary, DiarySearch, NoMemory  # noqa: E402
from backseat.ports import Command, Result, Status  # noqa: E402
from backseat.session import Session  # noqa: E402
from backseat.skills import SelfModification, SkillBook  # noqa: E402
from backseat.terminal import Terminal  # noqa: E402
from backseat.watch.link import Link  # noqa: E402
from backseat.world import World  # noqa: E402

NOTES = """Controls: go_to(target), talk() when next to someone, choose(index) in a dialogue,
explore(direction) to see new places, draw_weapon(), attack(target) when next to it, rest() when next to the farmer."""
DENS = [(4, -3), (-2, 4)]


class Village(Game):
    """The wolf comes back, fights cost health, and the weapon is put away after a kill."""
    kills = steps_since_kill = knocked_out = 0
    paid = False

    def step(self, dx, dy):
        super().step(dx, dy)
        if self.wolf_hp <= 0:
            self.steps_since_kill += 1
            if self.steps_since_kill >= 3:
                self.wolf_hp, self.npcs["wolf"] = 9, DENS[self.kills % 2]
                self.lines.append("A wolf howls nearby")

    def hit(self):
        alive = self.wolf_hp > 0
        super().hit()
        if alive and self.wolf_hp <= 0:
            self.kills, self.steps_since_kill, self.armed = self.kills + 1, 0, False
            self.lines.append("The wolf is dead. You put your weapon away")
        if self.hp <= 0:
            self.knocked_out += 1
            self.hero, self.hp, self.armed = (2, 1), 50, False
            self.lines.append("You were knocked out. You wake up at the farm")

    def talk(self):
        if self.near("farmer", 1) and self.quest:
            if self.kills >= 5 and not self.paid:
                self.paid = True
                self.lines.append("Farmer: five wolves! My sheep are safe. Take this gold")
            else:
                self.lines.append(f"Farmer: {self.kills} wolves dead. I pay when it is five")
        else:
            super().talk()


class Rules:
    """Plays without a language model, so that everybody can try the demo."""
    def __init__(self, *_):
        self.calls, self.cwd, self.way = [], "", 0
        self.promised = self.armed = self.won = False

    def decide(self, s):
        can = {}
        for c in s.possible_now:
            can.setdefault(c.verb, []).append(c)

        def do(verb, thought, category="routine", **args):
            c = next((c for c in can.get(verb, []) if all(c.args.get(k) == v for k, v in args.items())), None)
            return c and Decision(category, (c,), why="a fixed rule", thought=thought, reversible=True)
        if s.human_said:
            print("    The fixed rules do not understand words. Claude does.")
        hurt = s.me["hero"]["hp"] < 50
        if d := do("choose", "The farmer needs help, and I have time.", "quest", index=0):
            self.promised = True
        elif hurt:
            d = do("rest", "I am hurt. Here I can rest.") or do("go_to", "I am hurt, so back to the farm.", target="farmer")
        elif not self.promised:
            d = (do("talk", "Let us hear what he has to say.", "relationship")
                 or do("go_to", "There is somebody. I ask what is going on here.", target="farmer"))
        elif can.get("attack"):
            d = do("attack", "Now I strike.", "combat") if self.armed else do("draw_weapon", "A wolf! Weapon out.", "combat")
            self.armed = not self.armed      # after a fight the weapon is put away
        elif self.won and (d := do("talk", "I tell him that a wolf is dead.", "quest")):
            self.won = False
        elif self.won and (d := do("go_to", "The farmer should know that a wolf is dead.", "quest", target="farmer")):
            pass
        elif not s.seen.get("npc.wolf.dead"):
            d = do("go_to", "The wolf is in sight.", "combat", target="wolf")
        self.won |= any("The wolf is dead" in x for x in s.news)
        if not d:
            self.way += 1
            d = do("explore", "Nothing to do here. I look around.", "exploration",
                   direction=("east", "north", "west", "south")[self.way % 4])
        return d or Decision("routine", (Command("explore", {"direction": "north"}),))


class Camera:
    """The page asks for pictures. This one is drawn and not taken from a screen."""
    game = None

    def frame(self):
        return draw(self.game)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--turns", type=int, default=40)
    p.add_argument("--model", default="claude-haiku-5-5")
    p.add_argument("--preset", choices=list(PRESETS), default="watch", help="how often it asks you")
    p.add_argument("--wait", type=seconds, metavar="SECONDS", help="how long it waits for an answer, or 'always' (default)")
    p.add_argument("--wait-big", type=seconds, metavar="SECONDS", help="the same for big decisions and for what cannot be undone")
    p.add_argument("--silent", action="store_true", help="do not write what it thinks, only its questions")
    p.add_argument("--limit", type=float, metavar="USD", help="stop when it cost so much, at API prices")
    p.add_argument("--adapter", choices=["engine", "screen"], default="screen")
    p.add_argument("--memory", choices=["search", "none"], default="search")
    p.add_argument("--mind", choices=["claude", "rules"], default="claude")
    p.add_argument("--page", action="store_true", help="show it at http://localhost:7490")
    p.add_argument("--skills", choices=[m.value for m in SelfModification], default="on")
    a = p.parse_args()

    game = Village()
    name = f"village-{time.strftime('%Y%m%d-%H%M%S')}"
    if (ROOT / "runs" / "demo" / name).exists():        # two in the same second
        time.sleep(1)
        name = f"village-{time.strftime('%Y%m%d-%H%M%S')}"
    folder = ROOT / "runs" / "demo" / name      # apart from real games: a page shows one game only
    folder.mkdir(parents=True)
    record.write(folder, program=record.program_version(ROOT / "src", ROOT / "examples"), model=a.model if a.mind == "claude" else "rules",
                 settings=vars(a), memory=a.memory, skills=[], save_game="start", helped=None)
    if a.page:
        from backseat.watch.server import Live, make_server
        Camera.game = game
        server = make_server(("127.0.0.1", 7490), ROOT / "runs" / "demo", Live(Camera, folder / "last.jpg"), {"127.0.0.1", "localhost"})
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print("Watch at http://localhost:7490")
    sensors, keys, blocks = {"engine": engine_adapter, "screen": screen_adapter}[a.adapter](game)

    def rest(_):
        if not game.near("farmer", 1):
            return Result(Status.FAILED, "you can only rest next to the farmer")
        game.hp = 100
        return Result(Status.DONE)
    talk = next(b for b in blocks if b.verb == "talk")
    talk._poll = lambda c: (game.talk(), Result(Status.DONE))[1] if game.near("farmer", 1) \
        else Result(Status.FAILED, "nobody is next to you")
    blocks.append(Do("rest", "rest", rest, offers=talk._offers))

    def doing(what):                 # for the page
        (folder / "doing.txt").write_text(what)
    world, coop, log = World(sensors), Gate("coop"), []

    class Watched(ClaudeMind if a.mind == "claude" else Rules):
        def decide(self, s):
            doing("thinks about what to do")
            d = super().decide(s)
            doing("acts")
            if a.page and a.mind == "rules":
                time.sleep(1)                # so that a human can follow
            c = d.options[d.choice]
            log.append({"turn": len(log) + 1, "category": d.category, "command": [c.verb, c.args],
                        "options": len(d.options), "reversible": d.reversible, "unsure": d.unsure,
                        "coop_would": Level(coop.level(d, body.category(c.verb))).name, "thought": d.thought, "why": d.why,
                        "new_skill": d.new_skill.name if d.new_skill else None, "hint": s.hint,
                        "character": vars(d.character) if d.character else None,
                        "hp": s.me["hero"]["hp"], "kills": game.kills})
            print(f"\n{len(log):2} [{d.category}, co-op: {log[-1]['coop_would']}] hp {game.hp} "
                  f"kills {game.kills} -> {c.verb} {c.args or ''}")
            return d

    mind = Watched(a.model)
    body = Body(blocks, keys, world, SkillBook(SelfModification(a.skills)))
    human = Terminal()
    memory = DiarySearch() if a.memory == "search" else NoMemory()
    s = Session(world, body, mind, human, Gate(a.preset, wait=a.wait, wait_big=a.wait_big), memory, Diary(str(folder / "diary.sqlite")),
                lambda t: print("   ", t), game_notes=NOTES, on_tick=lambda: time.sleep(0.12 if a.page else 0))
    human.join(s)
    link = Link(folder, human, s) if a.page else None
    s.silent = a.silent

    def after(n):
        save(folder / f"{n:02}.png", draw(game))
        record.add(folder, calls=len(mind.calls), usd=record.spent(mind.calls))
        (folder / "mind.json").write_text(json.dumps(s.show(), default=str))
        return game.paid
    try:
        play(s, a.turns, after, spent=lambda: record.spent(mind.calls), limit=a.limit)
    except (ModelError, NotInstalled) as e:
        print(f"\n{e}")
    finally:
        if link:
            link.close()
        (folder / "doing.txt").unlink(missing_ok=True)
        record.add(folder, helped=s.helped, ended=time.time(), calls=len(mind.calls), usd=record.spent(mind.calls))
        if mind.cwd:
            shutil.rmtree(mind.cwd, ignore_errors=True)
    n = max(len(mind.calls), 1)
    end = {"model": a.model if a.mind == "claude" else "rules", "adapter": a.adapter, "turns": len(log), "quest": game.quest,
           "paid": game.paid, "kills": game.kills, "knocked_out": game.knocked_out,
           "api_price_usd": round(sum(c["cost"] for c in mind.calls), 4),
           "seconds_per_decision": round(sum(c["ms"] for c in mind.calls) / n / 1000, 1),
           "skills": json.loads(body.book.dump()), "character": s.character.show(),
           "coop_questions": sum(x.get("coop_would") in ("ASK", "WAIT") for x in log)}
    print("\n" + json.dumps(end, indent=1))
    (folder / "decisions.json").write_text(json.dumps({"end": end, "log": log}, indent=1))
    print(folder)
    if a.page:
        print("The page stays open. Press Ctrl+C to end.")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
    return end


if __name__ == "__main__":
    main()
