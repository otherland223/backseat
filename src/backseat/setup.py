"""One configuration for all parts. A run knows which values it has, and from which named setup it began.

A setup is a file that names every value. Nothing is left to a default in the code, so two runs with the
same setup and the same program are the same experiment.

@relation(R-STUDY-14, scope=file)
"""
from __future__ import annotations

import pathlib
import tomllib
from typing import Any


class Setup:
    """`known`: for each part its values, and for each value what is allowed: a list of choices, or a type."""

    def __init__(self, known: dict[str, dict[str, Any]], folder: pathlib.Path):
        self.known, self.folder = known, folder

    def names(self) -> list[str]:
        return sorted(f.stem for f in self.folder.glob("*.toml"))

    def load(self, name: str) -> dict:
        """A setup by its name, or by the path of its file. It has to name each value, and no other."""
        file = pathlib.Path(name) if name.endswith(".toml") else self.folder / f"{name}.toml"
        if not file.exists():
            raise ValueError(f"there is no setup {name!r}. There are: {', '.join(self.names())}")
        values = tomllib.loads(file.read_text())
        values.pop("about", None)
        have = {f"{p}.{k}" for p, part in values.items() for k in part}
        need = {f"{p}.{k}" for p, part in self.known.items() for k in part}
        if have != need:
            raise ValueError(f"the setup {name!r} " + " and ".join(
                f"{word} {', '.join(sorted(keys))}" for word, keys in (("does not say", need - have), ("has the unknown", have - need)) if keys))
        for key in sorted(need):
            self._check(key, values[key.split(".")[0]][key.split(".")[1]])
        return values

    def _check(self, key: str, value) -> None:
        part, name = key.split(".")
        allowed = self.known[part][name]
        if isinstance(allowed, (type, tuple)):
            # In Python true is a number too, and that would hide a mistake
            ok = isinstance(value, allowed) and not (isinstance(value, bool) and bool not in (allowed if isinstance(allowed, tuple) else (allowed,)))
            if not ok:
                raise ValueError(f"{key} is {value!r}, but it has to be {getattr(allowed, '__name__', 'a number or a word')}")
        elif not all(v in allowed for v in (value if isinstance(value, list) else [value])):
            raise ValueError(f"{key} is {value!r}. Possible: {', '.join(map(str, allowed))}")

    def change(self, values: dict, wish: str) -> None:
        """One value from the command line: part.name=value. Several values of a list are parted by commas."""
        key, sep, text = wish.partition("=")
        part, _, name = key.partition(".")
        if not sep or name not in self.known.get(part, {}):
            raise ValueError(f"{wish!r} is not part.name=value. The names are: " + ", ".join(f"{p}.{k}" for p, x in self.known.items() for k in x))
        old = values[part][name]
        if isinstance(old, list):
            new = [t for t in text.split(",") if t]
        elif text in ("true", "false"):
            new = text == "true"
        else:
            try:
                new = float(text) if "." in text else int(text)
            except ValueError:
                new = text
        self._check(key, new)
        values[part][name] = new

    @staticmethod
    def flat(values: dict) -> dict:
        return {f"{p}.{k}": v for p, part in values.items() for k, v in part.items()}

    def told(self, name: str, values: dict) -> dict:
        """For the record of the run: the name of the setup, each value, and what was changed against the named setup."""
        base, now = self.flat(self.load(name)), self.flat(values)
        return {"name": name, "changed": {k: v for k, v in now.items() if v != base[k]}, "values": values}

    @staticmethod
    def line(told: dict) -> str:
        changed = ", ".join(f"{k}={','.join(v) if isinstance(v, list) else v}" for k, v in told["changed"].items())
        return f"Setup: {told['name']}" + (f", with {changed}" if changed else ", unchanged")
