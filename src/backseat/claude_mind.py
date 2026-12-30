"""Claude as the player, through `claude -p` on the user's own subscription.

One stateless call for each decision: everything it knows is in the Situation.

@relation(R-MIND-2, scope=file)
"""
from __future__ import annotations

import base64
import copy
import json
import tempfile
from dataclasses import asdict

from .character import Change
from .claude_cli import ask
from .gate import CATEGORIES, Decision
from .goals import SOURCES, STATES, GoalChange
from .notebook import NoteChange
from .ports import Command
from .session import Situation
from .skills import OPS, Recipe

_COMMAND = {"type": "object", "required": ["verb", "args"], "additionalProperties": False,
            "properties": {"verb": {"type": "string"}, "args": {"type": "object"}}}
_CONDITIONS = {"type": "array", "items": {
    "type": "object", "required": ["key", "op"], "additionalProperties": False,
    "properties": {"key": {"type": "string"}, "op": {"enum": sorted(OPS)}, "value": {}}}}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["thought", "category", "options", "choice", "why", "reversible", "unsure"],
    "properties": {
        "thought": {"type": "string"}, "category": {"enum": list(CATEGORIES)},
        "options": {"type": "array", "minItems": 1, "items": _COMMAND},
        "choice": {"type": "integer"}, "why": {"type": "string"},
        "reversible": {"enum": ["yes", "no", "unknown"]}, "unsure": {"type": "boolean"},
        "for_goal": {"type": "integer"},
        "goals": {"type": "array", "maxItems": 3, "items": {
            "type": "object", "additionalProperties": False, "required": ["id", "text", "state", "source", "why"],
            "properties": {"id": {"type": "integer"}, "text": {"type": "string"}, "state": {"enum": list(STATES)},
                           "source": {"enum": list(SOURCES)}, "why": {"type": "string"}}}},
        "character": {
            "type": "object", "additionalProperties": False,
            "required": ["name", "text", "strength", "because", "for_human"],
            "properties": {"name": {"type": "string"}, "text": {"type": "string"},
                           "strength": {"type": "integer"}, "because": {"type": "string"},
                           "for_human": {"type": "boolean"}}},
        "new_skill": {
            "type": "object", "additionalProperties": False,
            "required": ["name", "about", "steps", "success"],
            "properties": {"name": {"type": "string"}, "about": {"type": "string"},
                           "params": {"type": "array", "items": {"type": "string"}},
                           "needs": _CONDITIONS, "stop": _CONDITIONS, "success": _CONDITIONS,
                           "steps": {"type": "array", "minItems": 1, "items": _COMMAND}}}}}

FORMAT = """
Each turn you get the situation as JSON and answer with one decision.
- thought: one or two sentences, spoken to the human beside you.
- options: the real alternatives as commands, choice: the index of the one you take.
  Take commands from possible_now, or another one from verbs when you have a reason.
- category: what kind of decision this is. Judge it honestly, because it controls whether the human
  is asked. story: changes where the story goes. moral: right and wrong. routine: small steps.
- reversible: "no" only when it closes a door in the story for good, such as killing a person,
  breaking a promise or giving away something unique. Ordinary fights, walks, purchases and talks: "yes".
- unsure: true when several options look equally good to you.
- goals (optional): only what changed. A new goal has id 0, for example when somebody asks for something, when the
  human wants something, or when you want to find out something. Else the id from `goals` in the situation, with its new
  state. text: what to reach, in one short sentence that you still understand in some hours, with names and places.
  source: person (somebody in the game asked), human (the human beside you asked), self. Not for small steps.
  Without an open goal, make one. Close what is done or cannot be done any more.
  A goal from `game` is what the quest log of the game says, and it is right. Compare your other goals with it.
  `first_words` is how a goal began. When the text says something else now, the first words are right.
- for_goal: the id of the open goal that this decision serves, 0 when none.
- new_skill (optional): a recipe from existing verbs. Write parameters as {target} in args and keys.
  steps run in order. needs, stop and success are conditions on keys from `seen`,
  for example {"key": "npc.{target}.dead", "op": "is", "value": true}. success is checked in the game.
  The new skill can be used from your next turn. When `hint` is not empty, take it seriously.
- character (optional, rare): change one of your values. name: one word, text: the value in one sentence that starts with I,
  strength: 0 (gone) to 5, because: what happened. for_human: true only when the human asked for
  this change in human_said. Leave it out when you are neutral."""


GOALS = FORMAT[FORMAT.index("- goals (optional)"):FORMAT.index("- new_skill (optional)")]
NOTES = """- notes (optional): your own notebook, `my_notes`. Nobody else writes in it, and nobody corrects it. Apart from it you
  remember only what stands in `recent`. All else is gone with the next turn. What you note, and how, is up to you.
  id 0 makes a new note. The id of a note replaces it, and with an empty text deletes it. Two drawers:
  "how to play": how this game works. You keep it in every later run.
  "this story": this playthrough, also what you want to reach.
  The space is limited, `space` says how much is used.
- `goals` in the situation are wishes of the human beside you.
"""
NOTE = {"type": "array", "maxItems": 5, "items": {
    "type": "object", "additionalProperties": False, "required": ["id", "drawer", "text"],
    "properties": {"id": {"type": "integer"}, "drawer": {"type": "string"}, "text": {"type": "string"}}}}


PICTURE = """- Before the situation you get the game as a picture, as it is now. You see it yourself. `seen` can hold what a first
  look found in it, with names that you can use as targets. The picture counts when the two differ.
"""


def content(data: dict, pictures: list) -> str | list:
    """What the mind gets: the situation as text, and before it each picture that an encoder gives.

    @relation(R-STUDY-8, scope=function)
    """
    text = json.dumps(data, indent=1)
    if not pictures:
        return text
    return [*({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(p).decode()}}
              for p in pictures), {"type": "text", "text": text}]


def form(notebook: dict | None) -> tuple[str, dict]:
    """The instructions and the form of the answer. A player with a notebook has no list of goals beside it."""
    if notebook is None:
        return FORMAT, SCHEMA
    schema = copy.deepcopy(SCHEMA)
    for name in ("goals", "for_goal"):
        del schema["properties"][name]
    schema["properties"]["notes"] = NOTE | {"items": NOTE["items"] | {"properties": NOTE["items"]["properties"] | {"drawer": {"enum": list(notebook)}}}}
    return FORMAT.replace(GOALS, NOTES), schema


class ClaudeMind:
    def __init__(self, model: str = "claude-haiku-5-5", timeout: int = 120, effort: str = "low"):
        # Low effort: on eight real moments the decisions were as good, 15 % faster and half the price.
        self.model, self.timeout, self.effort = model, timeout, effort
        self.calls: list[dict] = []
        self.cwd = tempfile.mkdtemp(prefix="backseat-mind-")   # empty: no project files leak in

    def _ask(self, system: str, prompt: str | list, schema: dict = SCHEMA) -> dict:
        answer, cost = ask(system, prompt, schema, self.model, self.effort, self.cwd, self.timeout)
        self.calls.append(cost)
        return answer

    def decide(self, situation: Situation) -> Decision:
        data = asdict(situation)
        space, pictures = data.pop("notebook"), data.pop("pictures")
        data.pop("numbers")                   # a model that is reached over the internet cannot read them
        text, schema = form(space)
        if space is not None:
            data |= {"my_notes": data.pop("memories"), "space": space}
        return parse(self._ask(data.pop("primer") + "\n" + text + (PICTURE if pictures else ""), content(data, pictures), schema))


def parse(a: dict) -> Decision:
    options = tuple(Command(o["verb"], o["args"]) for o in a["options"])
    skill, change = a.get("new_skill"), a.get("character")
    return Decision(
        category=a["category"], options=options, why=a["why"], thought=a["thought"],
        choice=a["choice"] if 0 <= a["choice"] < len(options) else 0,
        reversible={"yes": True, "no": False}.get(a["reversible"]), unsure=a["unsure"],
        goals=tuple(GoalChange(**g) for g in a.get("goals") or ()), for_goal=a.get("for_goal") or 0,
        notes=tuple(NoteChange(**n) for n in a.get("notes") or ()),
        new_skill=Recipe.from_dict(skill) if skill else None,
        character=Change(**change) if change else None)
