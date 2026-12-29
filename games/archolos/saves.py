# Requirements: R-MIND-8, R-BODY-4
"""Copies of the quick save, because the game has only one."""
import pathlib
import shutil
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
SAVES = pathlib.Path.home() / ".local/share/Steam/steamapps/common/TheChroniclesOfMyrtana/saves_thechroniclesofmyrtana_motd"


def keep_old_save(most=5):
    """The game has only one quick save. Another run may have left its story there, so it is copied before it is replaced."""
    old = ROOT / "runs" / "saves"
    if (SAVES / "quicksave").exists():
        shutil.copytree(SAVES / "quicksave", old / time.strftime("%Y%m%d-%H%M%S"), dirs_exist_ok=True)
        for f in sorted(old.iterdir())[:-most]:
            shutil.rmtree(f)


class GoodSave:
    """A copy of the quick save from a time when the story went on. The quick save itself may lie in the middle of the sea."""

    def __init__(self, folder, progress):
        self.place, self.progress = folder / "good-save", progress

    def saved(self) -> None:
        """The game has saved. Keep it, if something new has happened a short time ago."""
        if self.progress.since <= 4 and (SAVES / "quicksave").exists():
            new = self.place.with_name("good-save.new")
            shutil.rmtree(new, ignore_errors=True)
            shutil.copytree(SAVES / "quicksave", new)
            shutil.rmtree(self.place, ignore_errors=True)
            new.rename(self.place)

    def is_lost(self) -> bool:
        return self.progress.lost and self.place.exists()

    def bring_back(self) -> None:
        keep_old_save()
        shutil.copytree(self.place, SAVES / "quicksave", dirs_exist_ok=True)
        self.progress.start_again(f"{self.progress.last} (then you got lost and went back to there)")
