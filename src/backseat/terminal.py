"""The human beside the player, at a terminal and at the page: gives directions, answers questions, stops.

@relation(R-ASK-1, R-ASK-4, R-STEER-4, scope=file)
"""
from __future__ import annotations

import queue
import sys
import threading
import time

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
                          "my turn" to play yourself, "your turn" to give it back,
                          or "goal: ..." for something that it shall reach
When it asks you:         the number of an answer, your own words, or only Enter to let it decide"""


class Terminal:
    """Reads lines all the time, so that a word counts at once and not only when there is a question."""

    def __init__(self, lines=None, show=print):
        self.lines, self.show = keyboard() if lines is None else lines, show
        self.session = None
        self.closed, self.page = False, False       # no more typed lines. A page can answer too
        self.question = None                        # what is asked now, for the page
        self._asked, self._answers, self._number = False, queue.Queue(), 0

    @property
    def gone(self) -> bool:
        """Nobody can answer any more."""
        return self.closed and not self.page

    PLAIN = {"go_to": "Go to: {}", "follow": "Follow: {}", "interact": "Talk to, take or use: {}", "turn": "Look {}",
             "load_game": "Go back to the last save", "go_back": "Go back to where something last happened", "read_quests": "Read the quest log", "swim_up": "Swim up",
             "take_all": "Take everything", "close_window": "Close this window"}
    _LOOK = object()                                # no answer, but something has changed

    def join(self, session) -> None:
        self.session = session
        self.show(HELP)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for line in self.lines:
            self.hear(line.strip())
        self.closed = True
        self._answers.put(self._LOOK)

    def hear(self, text: str) -> None:
        if text.lower() == "stop":
            self.session.stop()
            self.show('    It stopped. Say something, or "go on".')
            self._answers.put(None)
        elif text.lower() in ("go on", "go", "your turn"):
            self.session.go_on()
        elif text.lower() == "my turn":
            self.session.take_over()
            self.show('    You play now. It watches until you say "your turn".')
        elif text.lower().startswith("goal:"):
            self.show("    " + (self.session.set_goal(GoalChange(text=text[5:].strip(), source="human")) or "nothing changed"))
        elif self._asked:
            self._answers.put(text)
        elif text:
            self.session.say(text)

    def answer(self, number: int, text: str) -> None:
        """An answer from the page. It counts only for the question that the page showed."""
        q = self.question
        if q and q["number"] == number and self._asked:
            self._answers.put(text)

    def wake(self) -> None:
        """Closes an open question without an answer."""
        self._answers.put(None)

    def hold(self, number: int) -> None:
        """The human is writing an answer, so the time does not run out."""
        q = self.question
        if q and q["number"] == number:
            q["held"] = True

    def opinion(self, decision) -> None:
        """The AI has finished thinking while the question is open: what it would do, and why."""
        q = self.question
        if q and q["own"] == -1:
            own = decision.options[decision.choice]
            if own in q["commands"]:
                q["own"], q["why"] = q["commands"].index(own), decision.why
                self.show(f"    It would take {q['own'] + 1}: {decision.why}")
            else:
                q["why"] = f"It would rather do something else, {self._words(own)}: {decision.why}"
                self.show(f"    {q['why']}")

    def left(self) -> float | None:
        """Seconds until the open question ends without an answer. None: it stays open."""
        q = self.question
        limit = None if not q or q["held"] else q["patience"]()
        return None if limit is None else max(0.0, q["since"] + limit - time.monotonic())

    def _open(self, why: str, options: list[str], replies: list[str], own: int | None, patience, commands=()) -> None:
        while not self._answers.empty():
            self._answers.get()                     # said before the question
        self._number += 1
        self.question = {"number": self._number, "why": why, "options": options, "replies": replies, "own": own,
                         "patience": patience, "since": time.monotonic(), "held": False, "commands": commands}
        self._asked = True

    def _close(self) -> None:
        self._asked, self.question = False, None

    def _wait(self) -> str | None:
        """The next answer, or None: stopped, out of time, or nobody is there."""
        while not self.gone:
            left = self.left()
            if left == 0:
                self.show("    No answer, so it decides by itself.")
                return None
            try:                                    # short, because the setting can change meanwhile
                answer = self._answers.get(timeout=min(left or 0.5, 0.5))
            except queue.Empty:
                continue
            if answer is not self._LOOK:
                return answer
        return None

    def ask(self, decision, patience) -> int | str | None:
        n = len(decision.options)
        self._open(decision.why, [self._words(o) for o in decision.options], [str(i + 1) for i in range(n)], decision.choice, patience, decision.options)
        self.show(f"\n    {decision.why or 'Your decision:'}")
        for i, o in enumerate(decision.options):
            self.show(f"    {i + 1}  {self._words(o)}{'   (its own choice)' if i == decision.choice else ''}")
        try:
            while True:
                answer, own = self._wait(), self.question["own"]
                if answer is None or not answer.isdigit():
                    return own if answer == "" else answer
                if 1 <= int(answer) <= len(decision.options):
                    return int(answer) - 1
                self.show(f"    a number from 1 to {n}, please")
        finally:
            self._close()

    def _words(self, command) -> str:
        """For an answer in a dialogue the line itself, not its number."""
        lines, index = (self.session.last_seen if self.session else {}).get("dialogue.choices", ()), command.args.get("index")
        if isinstance(index, int) and 0 <= index < len(lines):
            return f'"{lines[index]}"'
        about = " ".join(map(str, command.args.values()))
        if command.verb in self.PLAIN:
            return self.PLAIN[command.verb].format(about)
        return f"{command.verb} {about}".strip().replace("_", " ")

    def approve(self, recipe) -> bool:
        self.show(f"\n    New skill {recipe.name}: {recipe.about}. Allow it? (yes or no)")
        self._open(f"New skill {recipe.name}: {recipe.about}. Allow it?", ["Yes", "No"], ["yes", "no"], None, lambda: None)
        try:
            answer = self._wait() or ""
            if answer.lower() not in ("", "y", "yes", "n", "no"):
                self.session.say(answer)             # own words are a direction, and no permission
            return answer.lower() in ("y", "yes")
        finally:
            self._close()
