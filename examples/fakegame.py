"""A tiny game with two unrelated adapters: engine access, and screen plus keys."""
from backseat.ports import Access, Command, Event, Fact, Result, Status

P = Access.PLAYER
CHOICES = ("I will help", "Not my problem")


class Game:
    def __init__(self):
        self.hero, self.talking, self.quest = (0, 0), False, None
        self.npcs = {"farmer": (3, 2), "bandit": (9, 9), "wolf": (4, -3)}  # the bandit is hidden
        self.hp, self.armed, self.wolf_hp = 100, False, 9
        self.lines = []

    def step(self, dx, dy):
        self.hero = (self.hero[0] + dx, self.hero[1] + dy)

    def near(self, npc, reach):
        return max(abs(a - b) for a, b in zip(self.hero, self.npcs[npc])) <= reach

    def hit(self):
        """Bare hands do nothing, and the wolf always bites back."""
        if self.near("wolf", 1) and self.wolf_hp > 0:
            self.wolf_hp -= 3 if self.armed else 0
            self.hp -= 10

    def talk(self):
        if self.near("farmer", 1):
            self.talking = True
            self.lines.append("Farmer: wolves killed my sheep")

    def choose(self, i):
        if self.talking:
            self.talking, self.quest = False, CHOICES[i]
            self.lines.append(f"Hero: {CHOICES[i]}")


class _Ears:
    def __init__(self, game):
        self.game, self._heard = game, 0

    def events(self):
        new, self._heard = self.game.lines[self._heard:], len(self.game.lines)
        return [Event("dialogue", line, access=P) for line in new]


class EngineSensor(_Ears):
    """Knows everything, so it has to label what a player could see."""
    name = "engine"

    def read(self):
        g = self.game
        facts = [Fact("hero.pos", g.hero, self.name, P), Fact("hero.hp", g.hp, self.name, P),
                 Fact("npc.wolf.dead", g.wolf_hp <= 0, self.name,
                      P if g.near("wolf", 5) else Access.PRIVILEGED)]
        facts += [Fact(f"npc.{n}.pos", p, self.name, P if g.near(n, 5) else Access.PRIVILEGED)
                  for n, p in g.npcs.items()]
        if g.talking:
            facts.append(Fact("dialogue.choices", CHOICES, self.name, P))
        return facts


class ScreenSensor(_Ears):
    """Sees only what is drawn, and is less certain."""
    name = "screen"

    def read(self):
        g = self.game
        facts = [Fact("hero.pos", g.hero, self.name, P, 0.8), Fact("hero.hp", g.hp, "hud", P)]
        if g.near("wolf", 5):
            facts.append(Fact("npc.wolf.dead", g.wolf_hp <= 0, self.name, P, 0.8))
        facts += [Fact(f"npc.{n}.pos", p, self.name, P, 0.8)
                  for n, p in g.npcs.items() if g.near(n, 5)]
        if g.talking:
            facts.append(Fact("dialogue.choices", CHOICES, self.name, P, 0.8))
        return facts


class Keys:
    MOVES = {"w": (0, 1), "s": (0, -1), "a": (-1, 0), "d": (1, 0)}

    def __init__(self, game):
        self.game, self.pressed, self.released = game, [], 0

    def press(self, key):
        self.pressed.append(key)
        if key in self.MOVES:
            self.game.step(*self.MOVES[key])
        elif key == "e":
            self.game.talk()
        elif key == "f":
            self.game.armed = True
        elif key == "x":
            self.game.hit()
        elif key.isdigit():
            self.game.choose(int(key) - 1)

    def release_all(self):
        self.released += 1


class _Run:
    def __init__(self, poll):
        self.poll = poll

    def cancel(self):
        pass


class Do:
    """A block made from a function that is polled until it returns a Result."""
    def __init__(self, verb, name, poll, ready=lambda c, w: True, offers=lambda w: [],
                 category=None):
        self.category = category
        self.verb, self.name, self._poll, self.ready, self._offers = verb, name, poll, ready, offers

    def offers(self, world):
        return [Command(self.verb, args) for args in self._offers(world)]

    def start(self, command, world):
        return _Run(lambda: self._poll(command))


DONE = Result(Status.DONE)


class Explore:
    """Walk five steps in one direction, to see what is there."""
    verb, name = "explore", "walk-and-look"
    WAYS = {"north": "w", "south": "s", "west": "a", "east": "d"}

    def __init__(self, keys):
        self.keys, self.ready = keys, lambda c, w: c.args.get("direction") in self.WAYS

    def offers(self, world):
        return [Command(self.verb, {"direction": d}) for d in self.WAYS]

    def start(self, command, world):
        left = [self.WAYS[command.args["direction"]]] * 5

        def poll():
            if not left:
                return DONE
            self.keys.press(left.pop())
        return _Run(poll)


def visible_npcs(world):
    return [{"target": k.split(".")[1]} for k in world.as_dict() if k.endswith(".pos")
            and k.startswith("npc.")]


def _next_to(world, npc):
    pos, hero = world.get(f"npc.{npc}.pos"), world.get("hero.pos")
    return pos is not None and max(abs(a - b) for a, b in zip(pos, hero)) <= 1


def near_farmer(world):
    return [{}] if _next_to(world, "farmer") else []


def near_wolf(world):
    return [{"target": "wolf"}] if _next_to(world, "wolf") and not world.get("npc.wolf.dead") else []


def answers(world):
    return [{"index": i} for i in range(len(world.get("dialogue.choices", ())))]


def always(world):
    return [{}]


def fight(game, keys):
    def attack(c):
        if game.wolf_hp <= 0:
            return DONE
        if not game.near("wolf", 1):
            return Result(Status.FAILED, "out of reach")
        keys.press("x")

    def draw(c):
        keys.press("f")
        return DONE

    return [Do("draw_weapon", "press-f", draw, offers=always), Do("attack", "press-x", attack, offers=near_wolf)]


def sign(n):
    return (n > 0) - (n < 0)


def engine_adapter(game):
    def go(c):
        if c.args["target"] not in game.npcs:
            return Result(Status.FAILED, "no way there")
        if game.near(c.args["target"], 1):
            return DONE
        tx, ty = game.npcs[c.args["target"]]
        game.step(sign(tx - game.hero[0]), sign(ty - game.hero[1]))

    def talk(c):
        game.talk()
        return DONE if game.talking else Result(Status.FAILED, "nobody answers")

    def choose(c):
        game.choose(c.args["index"])
        return DONE

    keys = Keys(game)
    return [EngineSensor(game)], keys, [
        Do("go_to", "engine-route", go, offers=visible_npcs), Do("talk", "engine-talk", talk, offers=near_farmer),
        Do("choose", "engine-choose", choose, offers=answers, category="story"), Explore(keys), *fight(game, keys)]


def screen_adapter(game):
    sensor, keys = ScreenSensor(game), Keys(game)

    def look():
        return {f.key: f.value for f in sensor.read()}

    def go(c):
        seen = look()
        target, hero = seen.get(f"npc.{c.args['target']}.pos"), seen["hero.pos"]
        if target is None:
            return Result(Status.FAILED, "lost sight of the target")
        dx, dy = target[0] - hero[0], target[1] - hero[1]
        if max(abs(dx), abs(dy)) <= 1:
            return DONE
        keys.press(("d" if dx > 0 else "a") if abs(dx) >= abs(dy) else ("w" if dy > 0 else "s"))

    def talk(c):
        keys.press("e")
        return DONE if "dialogue.choices" in look() else Result(Status.FAILED, "nobody answers")

    def choose(c):
        keys.press(str(c.args["index"] + 1))
        return DONE

    visible = lambda c, w: w.get(f"npc.{c.args['target']}.pos") is not None
    return [sensor], keys, [Do("go_to", "walk-by-sight", go, visible, visible_npcs),
                            Do("talk", "press-e", talk, offers=near_farmer),
                            Do("choose", "press-number", choose, offers=answers, category="story"),
                            Explore(keys),
                            *fight(game, keys)]
