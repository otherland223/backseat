#!/bin/bash
# Load the test save in the last slot of the load page. Works from inside the game.
cd "$(dirname "$0")/../../.."; exec uv run -q --no-project --with python-xlib --with numpy --with opencv-python-headless python games/screen.py key Escape , wait 0.7 , save runs/l1.png , key Up , wait 0.2 , key Return , wait 0.7 , key Up , wait 0.2 , key Up , wait 0.2 , save runs/l2.png , key Return , wait 4 , save runs/l3.png
