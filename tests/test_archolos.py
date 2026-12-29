"""What the adapter for Archolos reads from the picture without a model. The pictures are drawn here."""
import pathlib
import sys

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("Xlib")
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "games" / "archolos"))
from adapter import dead, health, in_world  # noqa: E402


def picture(full=None):
    """A dark night, and the bar at the bottom left when `full` is given."""
    f = np.full((720, 1280, 3), 6, np.uint8)
    if full is not None:
        f[690:711, 16:188] = (75, 85, 90)
        f[693:708, 19:185] = (2, 4, 2)
        f[693:708, 19:19 + round(166 * full)] = (14, 15, 110)
    return f


@pytest.mark.parametrize("full", [1, 0.5, 0.04])
def test_the_health_is_read_from_the_bar(full):  # R-SEE-3
    assert health(picture(full)) == pytest.approx(full, abs=0.03) and in_world(picture(full)) and not dead(picture(full))


def test_an_empty_bar_is_death_and_no_bar_is_a_conversation():  # R-SEE-3
    assert dead(picture(0)) and not in_world(picture(0))
    assert health(picture()) is None and not dead(picture()) and not in_world(picture())
