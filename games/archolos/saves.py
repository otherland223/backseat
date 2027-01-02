"""Copies of the quick save, because the game has only one.

@relation(R-MIND-8, R-BODY-10, scope=file)
"""
import pathlib
import re
import shutil
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
SAVES = pathlib.Path.home() / ".local/share/Steam/steamapps/common/TheChroniclesOfMyrtana/saves_thechroniclesofmyrtana_motd"


def keep_old_save(most=5):
    """The game has only one quick save. Another run may have left its story there, so it is copied before it is replaced."""
    old = ROOT / "runs" / "saves"
    if (SAVES / "quicksave").exists():
        shutil.copytree(SAVES / "quicksave", old / time.strftime("%Y%m%d-%H%M%S"), dirs_exist_ok=True)
        # Only its own copies, which are named by the time. A save that somebody gave a name stays.
        for f in sorted(f for f in old.iterdir() if re.fullmatch(r"\d{8}-\d{6}", f.name))[:-most]:
            shutil.rmtree(f)


class AutoSave:
    """Saves the game without asking the mind, which would save all the time: after something new, and every few decisions."""
    EVERY = 6

    def __init__(self, progress, save, is_safe):
        self.progress, self.save, self.is_safe = progress, save, is_safe
        self.last, self.waited = progress.last, 0

    def after_decision(self) -> bool:
        self.waited += 1
        new = self.progress.last != self.last
        if not (new or self.waited >= self.EVERY) or not self.is_safe():
            return False
        self.last, self.waited = self.progress.last, 0
        self.save()
        return True


class SaveBefore:
    """The quick save before the last one. The last one may lie in the jaws of an animal that nobody had seen."""

    def __init__(self, folder):
        self.place, self.there = folder / "save-before", False

    def keep(self) -> None:
        if (SAVES / "quicksave").exists():
            shutil.rmtree(self.place, ignore_errors=True)
            shutil.copytree(SAVES / "quicksave", self.place)
            self.there = True

    def bring_back(self) -> bool:
        """Once. Who dies there, too, has to decide something else."""
        if not self.there:
            return False
        shutil.copytree(self.place, SAVES / "quicksave", dirs_exist_ok=True)
        self.there = False
        return True


class GoodSave:
    """A copy of the quick save from a time when the story went on. The quick save itself may lie in the middle of the sea."""

    def __init__(self, folder, progress):
        self.place, self.progress = folder / "good-save", progress

    def saved(self) -> bool:
        """The game has saved. Keep it, if something new has happened a short time ago."""
        if self.progress.since <= 4 and (SAVES / "quicksave").exists():
            new = self.place.with_name("good-save.new")
            shutil.rmtree(new, ignore_errors=True)
            shutil.copytree(SAVES / "quicksave", new)
            shutil.rmtree(self.place, ignore_errors=True)
            new.rename(self.place)
            return True
        return False

    def is_lost(self) -> bool:
        return self.progress.lost and self.place.exists()

    def bring_back(self) -> None:
        keep_old_save()
        shutil.copytree(self.place, SAVES / "quicksave", dirs_exist_ok=True)
        self.progress.start_again(f"{self.progress.last} (then you went back to there)")
