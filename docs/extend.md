# Change a part

The core knows only the contracts in [`ports.py`](../src/backseat/ports.py). Whatever fulfils a contract can be plugged in. There is no base class to inherit from. All examples on this page run as [a test](../tests/test_docs.py).

## Another game

An adapter gives three things: sensors, keys, and building blocks. Here is a complete one, for a game with one door.

```python
from backseat.ports import Access, Command, Fact, Result, Status


class DoorGame:
    is_open = False


class DoorSensor:
    """Looks at the game. A real one reads the picture of the screen."""
    name = "screen"

    def __init__(self, game):
        self.game = game

    def read(self):
        return [Fact("door.open", self.game.is_open, self.name, Access.PLAYER),
                Fact("door.treasure_behind", True, self.name)]      # no label, so the mind never sees it

    def events(self):
        return []                                                   # what was said or shown since the last call


class DoorKeys:
    def __init__(self, game):
        self.game = game

    def press(self, key):
        self.game.is_open |= key == "e"

    def release_all(self):                                          # called when the human says stop
        pass


class OpenDoor:
    """A building block: one way to carry out one verb."""
    verb, name = "open", "press-e"

    def __init__(self, keys):
        self.keys = keys

    def offers(self, world):                                        # what makes sense now, as the player sees it
        return [] if world.get("door.open") else [Command("open", {})]

    def ready(self, command, world):
        return True

    def start(self, command, world):
        self.keys.press("e")
        return self

    def poll(self):                                                 # None means: still running
        return Result(Status.DONE)

    def cancel(self):
        pass
```

A block that decides something for the story, such as an answer in a dialogue, also has a `category`. Then you are asked at least as often as you want for this category, whatever the model says.

A large example is [Archolos](../games/archolos/adapter.py). For games with a camera behind the hero, the parts in [`sight`](../src/backseat/sight) can be used again: distances from the picture, walking around obstacles, and reaching the right person.

### Questions and keys in the window of the game

A game that runs in [gamescope](https://github.com/ValveSoftware/gamescope) gets this with a few lines. [`hands.py`](../games/hands.py) notices the keys of the human, and [`overlay.py`](../games/overlay.py) draws the questions on top of the picture. Neither knows a particular game. They only have to be told when a conversation offers a choice, because then the game itself takes the answer. [`play.py`](../games/archolos/play.py) of Archolos shows how they are connected.

## Another model

One method. It gets a `Situation` and returns a `Decision`.

```python
from backseat.gate import Decision


class FirstIdea:
    """Takes the first thing that is possible. A real one asks a language model."""

    def decide(self, situation):
        return Decision("routine", (situation.possible_now[0],), why="it was the first", reversible=True)
```

When your model gives no usable answer, raise `ModelError` from [`ports.py`](../src/backseat/ports.py). Then the play loop tries again. In a game that is played by its picture, the eyes are a separate model: see [`eyes.py`](../src/backseat/sight/eyes.py).

[`claude_mind.py`](../src/backseat/claude_mind.py) shows how a language model is asked, and how a bad answer is repaired.

## Another memory

Six methods and a name. It gets every event that the player could experience, and gives back what fits the moment.

```python
import json


class LastPeople:
    """Remembers only the last line of each person."""
    name = "last-people"

    def __init__(self):
        self.lines = {}

    def observe(self, event):                                       # something happened
        if event.kind == "dialogue" and ": " in event.text:
            who, line = event.text.split(": ", 1)
            self.lines[who] = line

    def recall(self, query, limit=5):                               # what fits this moment?
        return [f"{who} said: {line}" for who, line in self.lines.items() if who.lower() in query.lower()][:limit]

    def maintain(self, trigger):                                    # time to clean up or to summarise
        pass

    def snapshot(self):
        return json.dumps(self.lines).encode()

    def restore(self, data):
        self.lines = json.loads(data)

    def show(self):                                                 # for the page: everything it knows
        return [{"title": "People", "items": [{"text": line, "note": who} for who, line in self.lines.items()]}]
```

A memory never holds the goals of the player. Then a change of the memory does not change what the player wants, and the study can compare them.

## All together

```python
from backseat.body import Body
from backseat.gate import Gate
from backseat.memory import Diary
from backseat.session import Session
from backseat.world import World

game = DoorGame()
keys, world = DoorKeys(game), World([DoorSensor(game)])
session = Session(world, Body([OpenDoor(keys)], keys, world), FirstIdea(), None, Gate("watch"), LastPeople(), Diary())
session.turn()
assert game.is_open
```

The fourth part is the human. `None` is enough for "watch", which never asks. For the other steps, take [`Terminal`](../src/backseat/terminal.py), or your own object with `ask` and `approve`.
