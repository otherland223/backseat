# Requirements: R-ASK-1, R-STEER-4
"""The human beside the player, at a terminal: gives directions, answers questions, stops."""
from __future__ import annotations

import queue
import sys
import threading

from .goals import GoalChange


def keyboard():
    """The typed lines. Read without a buffer of Python: its lock would keep the program from ending."""
    try:
        with open(sys.stdin.fileno(), "rb", buffering=0, closefd=False) as f:
            for line in f:
                yield line.decode(errors="replace")
    except (OSError, ValueError, AttributeError):       # there is no keyboard
        return


HELP = """You can type at any time:  a direction in your own words, "stop", "go on",
                          or "goal: ..." for something that it shall reach
When it asks you:         the number of an answer, your own words, or only Enter to let it decide"""


class Terminal:
    """Reads lines all the time, so that a word counts at once and not only when there is a question."""

    def __init__(self, lines=None, show=print, patience: float = 20):
        self.lines, self.show, self.patience = keyboard() if lines is None else lines, show, patience
        self.session, self.gone = None, False       # gone: nobody can type any more
        self._asked, self._answers = False, queue.Queue()

    def join(self, session) -> None:
        self.session = session
        self.show(HELP)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for line in self.lines:
            self.hear(line.strip())
        self.gone = True
        self._answers.put(None)

    def hear(self, text: str) -> None:
        if text.lower() == "stop":
            self.session.stop()
            self.show('    It stopped. Say something, or "go on".')
            self._answers.put(None)
        elif text.lower() in ("go on", "go"):
            self.session.go_on()
        elif text.lower().startswith("goal:"):
            self.show("    " + (self.session.set_goal(GoalChange(text=text[5:].strip(), source="human")) or "nothing changed"))
        elif self._asked:
            self._answers.put(text)
        elif text:
            self.session.say(text)

    def ask(self, decision, wait: bool) -> int | str | None:
        while not self._answers.empty():
            self._answers.get()                     # said before the question
        self._asked = True
        self.show(f"\n    {decision.why or 'What do you want?'}")
        for i, o in enumerate(decision.options):
            self.show(f"    {i + 1}  {self._words(o)}{'   (its own choice)' if i == decision.choice else ''}")
        try:
            while True:
                if self.gone:
                    return None
                answer = self._answers.get(timeout=None if wait else self.patience)
                if answer is None or not answer.isdigit():
                    return decision.choice if answer == "" else answer
                if 1 <= int(answer) <= len(decision.options):
                    return int(answer) - 1
                self.show(f"    a number from 1 to {len(decision.options)}, please")
        except queue.Empty:
            return None
        finally:
            self._asked = False

    def _words(self, command) -> str:
        """For an answer in a dialogue the line itself, not its number."""
        lines, index = (self.session.last_seen if self.session else {}).get("dialogue.choices", ()), command.args.get("index")
        if isinstance(index, int) and 0 <= index < len(lines):
            return f'"{lines[index]}"'
        return " ".join([command.verb, *map(str, command.args.values())]).replace("_", " ")

    def approve(self, recipe) -> bool:
        self.show(f"\n    New skill {recipe.name}: {recipe.about}. Allow it? (yes or no)")
        while not self._answers.empty():
            self._answers.get()
        self._asked = True
        try:
            answer = "" if self.gone else (self._answers.get() or "")
            if answer.lower() not in ("", "y", "yes", "n", "no"):
                self.session.say(answer)             # own words are a direction, and no permission
            return answer.lower() in ("y", "yes")
        finally:
            self._asked = False
