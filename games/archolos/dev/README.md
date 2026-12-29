# Trials with the running game

Scripts to find mistakes in walking and reaching people. They press keys in the real game, so no player may run at the same time. You need a save game called "test" in the last slot of the load page.

- `load_test.sh`: loads this save game. The other scripts use it to begin at the same place each time.
- `try_walk.py X Y`: walks to one point of the picture and saves what happened.
- `ten_walks.py LIST.json FROM TO`: the same for a list of things. It needs a picture of the start, `runs/look0.png`, and the list `{"things": [{"name", "floor_x", "floor_y"}]}`, which Claude can make from that picture.
- `try_interact.py "looks" Name ...`: goes to one person after another, and checks that the right one answers.

The results are in the [manual checks](../../../docs/requirements/manual-checks.md).
